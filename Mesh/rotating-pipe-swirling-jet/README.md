# Axially rotating pipe

Resolve the mean flow speed across the periodic rotating-pipe section at swirl ratio Ns = 0.5. Use **Study 1**. Export `spf.U` (m/s).

1. Open the [official COMSOL model page](https://www.comsol.com/model/axially-rotating-pipe-and-swirling-jet-turbulent-flows-140251). Under **Download Files**, obtain [`rotating_pipe_swirling_jet.mph`](https://www.comsol.com/model/download/1521901/rotating_pipe_swirling_jet.mph) (model build 6.4.0.257), or open that model in the installed Application Libraries and save a local copy.
   The archived upstream file SHA-256 is `83c77a64cea7b24e8a260f2f2cb6de026b8a921ba84272f9e8b9c5c23b66144b`.
2. From the repository's `Mesh/` directory, set `SOURCE` to your copy and run the preparation command:

   ```sh
   CASE=rotating-pipe-swirling-jet
   SOURCE="/path/to/rotating_pipe_swirling_jet.mph"
   RUN="runs/$CASE"
   python3 tools/local_model.py prepare "$CASE" "$SOURCE" "$RUN/model.mph"
   ```

   The utility loads a copy, preserves the geometry and study bindings, clears stored solutions and replaces simulation mesh sequences with empty sequences. Open `$RUN/model.mph` and inspect the geometry, physical settings and study before meshing.
3. Build a mesh for the objective above, run the study and save `$RUN/candidate.mph`. Follow the [field export and reference instructions](../README.md#run-and-evaluate), then the [case evaluation steps](../README.md#solve-recovery).

**Paper observation.** The paper reports default-mesh solver failure. A radially graded mapped mesh recovered the near-wall speed profile.
