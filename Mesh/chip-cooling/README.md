# Chip cooling

Resolve the temperature distribution in the semiconductor chip under forced-air heat-sink cooling with surface-to-surface radiation. Use **Study 2 With Radiation**. Export `T` (K).

1. Open the [official COMSOL model page](https://www.comsol.com/model/electronic-chip-cooling-47721). Under **Download Files**, obtain `chip_cooling.mph` for COMSOL 6.4, or open that model in the installed Application Libraries and save a local copy.
2. From the repository's `Mesh/` directory, set `SOURCE` to your copy and run the preparation command:

   ```sh
   CASE=chip-cooling
   SOURCE="/path/to/chip_cooling.mph"
   RUN="runs/$CASE"
   python3 tools/local_model.py prepare "$CASE" "$SOURCE" "$RUN/model.mph"
   ```

   The utility loads a copy, preserves the geometry and study bindings, clears stored solutions and replaces simulation mesh sequences with empty sequences. Open `$RUN/model.mph` and inspect the geometry, physical settings and study before meshing.
3. Build a mesh for the objective above, run the study and save `$RUN/candidate.mph`. Follow the [field export and reference instructions](../README.md#run-and-evaluate), then the [case evaluation steps](../README.md#appendix-task).

**Paper observation.** From the appendix: preserve the radiation and forced-air cooling setup, compute the chip temperature, and deliver the populated mesh and temperature field.
