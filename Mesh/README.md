# Mesh

MeshBench evaluates the mesh choices of an agent operating COMSOL. The agent receives a native model with the geometry, materials, physics and solver settings in place. It builds a mesh, runs the prescribed study and exports the computed fields. The evaluator compares simulation outcomes.

| Example | Evaluation |
| --- | --- |
| [Rotating pipe flow](rotating-pipe-swirling-jet/) | Recover the near-wall speed field in a periodic pipe section. |
| [Silicon photonic modulator](silicon-on-insulator-modulator/) | Recover the electron-concentration field in a biased silicon ridge. |
| [Transient rolling contact](transient-rolling-contact/) | Improve stress accuracy in a pipe rolling inside a half-pipe. |
| [Copper contact switch](contact-switch/) | Improve current density and von Mises stress at the same contact. |
| [Chip cooling](chip-cooling/) | Reproduce the paper's appendix prompt for a chip cooled by forced air and radiation. |

Each example begins with the original model from COMSOL's Application Gallery. Its directory contains the source link, file name and commands to produce an unsolved input on your own machine. Use a licensed COMSOL Multiphysics 6.4 installation with the modules listed on the source page. Keep the source file and its notices, and follow the terms supplied with the model. The commands use Python 3.10+, NumPy, a POSIX shell and the COMSOL command-line launcher. Confirm that `comsol` is on your PATH before running them.

## Run and evaluate

Start with the commands in the selected example. They define `CASE`, `SOURCE` and `RUN` relative to this directory. Supply the agent only with `$RUN/model.mph`, the task objective in `$CASE/case.json`, the requested fields and the export instructions. Keep the unmodified source model, reference controls and case walkthrough outside its workspace.

Save the agent's solution as `$RUN/candidate.mph`. Export the mesh and fields on the common sample grid:

```sh
python3 tools/export_results.py "$CASE" "$RUN/candidate.mph" "$RUN/submission"
```

The output includes `mesh.mph` with a populated mesh and cleared solutions, and `fields.npz` with a value and domain identifier at each grid point. Each case specifies the study, field expressions, units, spatial extent and physical state. The exporter checks the saved solution before it writes the field archive.

For every example, establish the expert reference by solving the upstream model with its original mesh and exporting the fields:

```sh
python3 tools/local_model.py original "$CASE" "$SOURCE" "$RUN/original.mph"
python3 tools/export_results.py "$CASE" "$RUN/original.mph" "$RUN/controls/original"
```

### Solve recovery

For rotating pipe flow and the silicon modulator, the default mesh fails. To check the default, run `python3 tools/local_model.py default "$CASE" "$RUN/model.mph" "$RUN/default.mph"` and inspect the meshing or solver outcome. To evaluate an agent, transfer only the submitted mesh into the frozen input and rerun its prescribed study:

```sh
python3 tools/local_model.py replay "$CASE" "$RUN/model.mph" "$RUN/replayed.mph" --mesh "$RUN/submission/mesh.mph"
python3 tools/export_results.py "$CASE" "$RUN/replayed.mph" "$RUN/replay"
python3 tools/score.py "$CASE" "$RUN/replay/fields.npz" "$RUN/controls"
```

A recovery requires an independently completed replay with comparable fields. The field comparison checks finite coverage and reports error against the expert reference. The mesh input seeds the solve, including any adaptive remeshing prescribed by the original study.

### Mesh optimization

For rolling contact and the copper switch, build four control fields. The original expert reference was generated above. Generate the remaining three:

```sh
set -e
python3 tools/local_model.py default "$CASE" "$RUN/model.mph" "$RUN/default.mph"
python3 tools/export_results.py "$CASE" "$RUN/default.mph" "$RUN/controls/default"
for level in refined-1 refined-2; do
  python3 tools/local_model.py "$level" "$CASE" "$SOURCE" "$RUN/$level.mph"
  python3 tools/export_results.py "$CASE" "$RUN/$level.mph" "$RUN/controls/$level"
done
python3 tools/score.py "$CASE" "$RUN/submission/fields.npz" "$RUN/controls"
```

The comparison uses the submitted fields directly. Each field must cover at least 90% of usable original-reference samples. Admission requires the default-to-original normalized RMSE to exceed twice the largest distance among the three references plus 0.05. A win requires an admitted field to improve on the default by more than 0.01 against every reference, with no target field regressing by more than 0.01 against any reference. The score output also includes a secondary comparison with the original expert mesh. Reference meshes and field files are generated locally.

### Appendix task

For chip cooling, run the prescribed radiation study and export the temperature in the semiconductor. Use the comparison below for a field diagnostic against the expert reference. The appendix illustrates the agent prompt; its diagnostic does not contribute a leaderboard entry.

```sh
python3 tools/score.py "$CASE" "$RUN/submission/fields.npz" "$RUN/controls"
```

[Paper-cohort leaderboard](https://svd-ai-lab.github.io/cae-bench/#leaderboard) · [Request more tasks under NDA](mailto:jiweiqi@svdailab.com?subject=MeshBench%20task%20access)
