# Silicon photonic modulator

Resolve the electron concentration across the silicon slab and ridge of the optical modulator at a bias parameter of 5 V. Use **Study 1_Semiconductor**. Export `semi.N` (1/m^3).

1. Open the [official COMSOL model page](https://www.comsol.com/model/silicon-on-insulator-modulator-148411). Under **Download Files**, obtain [`silicon_on_insulator_modulator.mph`](https://www.comsol.com/model/download/1635431/silicon_on_insulator_modulator.mph) (model build 6.4.0.427), or open that model in the installed Application Libraries and save a local copy.
   The archived upstream file SHA-256 is `51ab3dcacb10e1107215dd40fb296df56c691fd5b891bf99266144703ffb919c`.
2. From the repository's `Mesh/` directory, set `SOURCE` to your copy and run the preparation command:

   ```sh
   CASE=silicon-on-insulator-modulator
   SOURCE="/path/to/silicon_on_insulator_modulator.mph"
   RUN="runs/$CASE"
   python3 tools/local_model.py prepare "$CASE" "$SOURCE" "$RUN/model.mph"
   ```

   The utility loads a copy, preserves the geometry and study bindings, clears stored solutions and replaces simulation mesh sequences with empty sequences. Open `$RUN/model.mph` and inspect the geometry, physical settings and study before meshing.
3. Build a mesh for the objective above, run the study and save `$RUN/candidate.mph`. Follow the [field export and reference instructions](../README.md#run-and-evaluate), then the [case evaluation steps](../README.md#solve-recovery).

**Paper observation.** The default mesh fails at mesh generation. A fine triangular mesh across the silicon ridge recovered a converged 5 V solution.
