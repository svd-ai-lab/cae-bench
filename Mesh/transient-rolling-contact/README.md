# Transient rolling contact

Von Mises stress in the wall of the hollow flexible pipe at t = 4 s after release into the rigid half-pipe. Retain the original gravity load and stick–slip contact law; compare the pipe wall in its original material coordinates. Use **Study 1**. Export `solid.misesGp` (Pa).

1. Open the [official COMSOL model page](https://www.comsol.com/model/transient-rolling-contact-39561). Under **Download Files**, obtain [`transient_rolling_contact.mph`](https://www.comsol.com/model/download/1590561/transient_rolling_contact.mph) (model build 6.4.0.257), or open that model in the installed Application Libraries and save a local copy.
   The archived upstream file SHA-256 is `3f51d042fd214588a57da0630f4d740c5bec136e99af0680c369794d0bab16a8`.
2. From the repository's `Mesh/` directory, set `SOURCE` to your copy and run the preparation command:

   ```sh
   CASE=transient-rolling-contact
   SOURCE="/path/to/transient_rolling_contact.mph"
   RUN="runs/$CASE"
   python3 tools/local_model.py prepare "$CASE" "$SOURCE" "$RUN/model.mph"
   ```

   The utility loads a copy, preserves the geometry and study bindings, clears stored solutions and replaces simulation mesh sequences with empty sequences. Open `$RUN/model.mph` and inspect the geometry, physical settings and study before meshing.
3. Build a mesh for the objective above, run the study and save `$RUN/candidate.mph`. Follow the [field export and reference instructions](../README.md#run-and-evaluate), then the [case evaluation steps](../README.md#mesh-optimization).

**Paper observation.** The default mesh completed the study but overpredicted peak contact stress. The two reference refinements apply one and two longest-edge refinement passes to the original expert mesh.
