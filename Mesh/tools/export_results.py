#!/usr/bin/env python3
"""Export sampled fields and a mesh-bearing COMSOL model from a saved solution."""
import argparse
import fcntl
import json
import math
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from zipfile import ZipFile

TOOLS = Path(__file__).resolve().parent


def pack_samples(work, destination, settings):
    import numpy as np

    expected = (math.prod(settings['shape']), 2)
    samples = {}
    for field in settings['fields']:
        table = np.loadtxt(work / (field + '.txt'), comments='%', dtype=np.float64, ndmin=2)
        if table.shape != expected:
            raise ValueError(f'{field} has dimensions {table.shape}, expected {expected}')
        samples[field] = table
    with destination.open('xb') as stream:
        np.savez_compressed(stream, **samples)
    with np.load(destination, allow_pickle=False) as archive:
        if set(archive.files) != set(samples):
            raise ValueError('Field archive is incomplete')
        for name, original in samples.items():
            stored = archive[name]
            if stored.dtype != original.dtype or not np.array_equal(stored, original, equal_nan=True):
                raise ValueError(f'Field archive readback differs for {name}')


def export_model(model, work, settings, case):
    for name in ('GridSpec', 'SampleFields', 'SampleSaved'):
        directory = case if name == 'GridSpec' else TOOLS
        shutil.copyfile(directory / (name + '.java'), work / (name + '.java'))
        subprocess.run(['comsol', 'compile', name + '.java'], cwd=work, check=True)
        if not (work / (name + '.class')).is_file():
            raise RuntimeError(f'COMSOL could not compile {name}')
    (work / 'solution.mph').symlink_to(model)
    # COMSOL's native table API can read and write the working directory in protected mode.
    (work / 'fields.verified.txt').write_text('0 0\n')
    native_log = work / 'comsol.log'
    command = ['comsol', 'batch', '-np', '2', '-inputfile', 'SampleSaved.class', '-nosave',
               '-batchlog', str(native_log)]
    console = work / 'export.log'
    with console.open('wb') as log:
        process = subprocess.Popen(command, cwd=work, stdout=log, stderr=subprocess.STDOUT,
                                   start_new_session=True)
        try:
            while not (work / 'samples.ready.txt').exists() and process.poll() is None:
                time.sleep(0.1)
            if (work / 'samples.ready.txt').exists():
                pack_samples(work, work / 'fields.npz', settings)
                acknowledgment = work / 'acknowledgment.tmp'
                acknowledgment.write_text('1 0\n')
                acknowledgment.replace(work / 'fields.verified.txt')
            process.wait()
        finally:
            if process.poll() is None:
                os.killpg(process.pid, signal.SIGTERM)
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    os.killpg(process.pid, signal.SIGKILL)
                    process.wait()
    messages = console.read_text(errors='replace')
    print(messages, end='', flush=True)
    if process.returncode or 'EXPORT_COMPLETE' not in messages.splitlines():
        if native_log.exists():
            print(native_log.read_text(errors='replace'), file=sys.stderr)
        raise RuntimeError('Field and mesh export failed. Check the saved study and its solution.')
    with ZipFile(work / 'mesh.mph') as mesh:
        if 'dmodel.xml' not in mesh.namelist() or not any(
                re.fullmatch(r'mesh\d+\.mphbin', entry.filename) and entry.file_size > 0
                for entry in mesh.infolist()):
            raise ValueError('Saved model contains no stored mesh')
        if mesh.testzip() is not None:
            raise ValueError('Unreadable mesh model')


def publish(work, destination, settings):
    # Keep renames on one filesystem, including when destination is a mounted directory.
    destination.mkdir(parents=True, exist_ok=True)
    lock = os.open(destination, os.O_RDONLY | os.O_DIRECTORY)
    try:
        fcntl.flock(lock, fcntl.LOCK_EX)
        with tempfile.TemporaryDirectory(dir=destination, prefix='.field-export-') as temporary:
            staging = Path(temporary)
            staged = {}
            for native, name in [('fields.npz', settings['output_fields']), ('mesh.mph', settings['output_mesh'])]:
                target = destination / name
                if target.is_symlink() or (target.exists() and not target.is_file()):
                    raise ValueError(f'Expected a regular output file: {target}')
                previous = (staging / (name + '.previous')) if target.exists() else None
                if previous is not None:
                    os.link(target, previous)
                new = staging / name
                shutil.copyfile(work / native, new)
                staged[target] = (new, previous)
            installed = []
            try:
                for target, (new, previous) in staged.items():
                    new.replace(target)
                    installed.append((target, previous))
            except BaseException:
                for target, previous in reversed(installed):
                    if previous is None:
                        target.unlink(missing_ok=True)
                    else:
                        previous.replace(target)
                raise
    finally:
        os.close(lock)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('case', type=Path, help='public case directory')
    parser.add_argument('model', type=Path, help='saved solution MPH file')
    parser.add_argument('directory', type=Path, help='output directory for the fields and mesh')
    args = parser.parse_args()
    model = args.model.resolve(strict=True)
    settings = json.loads((args.case / 'sampling.json').read_text())
    destination = args.directory.absolute()
    if any((destination / settings[key]).resolve() == model for key in ('output_fields', 'output_mesh')):
        parser.error('The export would overwrite the input model')
    with tempfile.TemporaryDirectory(prefix='field-export-') as directory:
        work = Path(directory)
        export_model(model, work, settings, args.case.resolve())
        publish(work, destination, settings)
    print(destination / settings['output_fields'])
    print(destination / settings['output_mesh'])


if __name__ == '__main__':
    main()
