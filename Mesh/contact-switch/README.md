# Copper contact switch

Resolve the steady-state current density magnitude and von Mises stress in the copper hooks near their contact surfaces with 1 mV applied across the switch. Use **Study 1** (`std1`), including both stationary steps. Export `ec.normJ` (A/m^2); `solid.misesGp` (Pa).

1. Open the [official COMSOL model page](https://www.comsol.com/model/contact-switch-4119). Under **Download Files**, obtain [`contact_switch.mph`](https://www.comsol.com/model/download/1546911/contact_switch.mph) (model build 6.4.0.258), or open that model in the installed Application Libraries and save a local copy.
2. From the repository's `Mesh/` directory, set `SOURCE` to your copy and run the preparation command:

   ```sh
   CASE=contact-switch
   SOURCE="/path/to/contact_switch.mph"
   RUN="runs/$CASE"
   python3 tools/local_model.py prepare "$CASE" "$SOURCE" "$RUN/model.mph"
   ```

   The utility loads a copy, preserves the geometry and study bindings, clears stored solutions and replaces simulation mesh sequences with empty sequences. Open `$RUN/model.mph` and inspect the geometry, physical settings and study before meshing.
3. Build a mesh for the objective above, run the study and save `$RUN/candidate.mph`. Follow the [field export and reference instructions](../README.md#run-and-evaluate), then the [case evaluation steps](../README.md#mesh-optimization).

**Paper observation.** Local refinement of the copper contact faces improved both fields. The two controls scale the original mesh size features by 0.90 and 0.80.
