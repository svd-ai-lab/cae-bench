import com.comsol.model.Model;
import com.comsol.model.SolverFeature;
import com.comsol.model.StudyFeature;
import com.comsol.model.util.ModelUtil;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.Map;
import java.util.Set;

/** Inspect the submitted study and read saved solutions without running any solver. */
public class SampleSaved {
    private static void record(Model model, StudyFeature step, String solution,
                               Map<String, Set<String>> byField) {
        if (step == null || model.sol(solution).isEmpty()) {
            return;
        }
        for (int i = 0; i < GridSpec.FIELDS.length; i++) {
            String type = step.getType();
            boolean activeStudy;
            switch (GridSpec.PARAMETERS[i]) {
                case "freq":
                    activeStudy = type.equals("Frequency") || type.equals("Frequencymodal");
                    break;
                case "t":
                    activeStudy = type.equals("ExplicitDynamics") || type.equals("Time")
                        || type.equals("Transient");
                    break;
                default:
                    activeStudy = type.equals("Stationary");
            }
            if (!GridSpec.STUDY_STEP_TYPES[i].isEmpty()) {
                activeStudy = type.equals(GridSpec.STUDY_STEP_TYPES[i]);
            }
            String label = GridSpec.STUDY_STEP_LABELS[i];
            if (!label.isEmpty() && !label.equals(step.label())) continue;
            boolean hasParameter = GridSpec.STATE_PARAMETERS[i].length == 0
                || java.util.Arrays.asList(model.sol(solution).getPNames())
                .containsAll(java.util.Arrays.asList(GridSpec.STATE_PARAMETERS[i]));
            if (activeStudy && hasParameter && SampleFields.outerMatches(model.sol(solution), i) && step.activate(GridSpec.PHYSICS[i])) {
                byField.get(GridSpec.FIELDS[i]).add(solution);
            }
        }
    }

    /** A sweep can store each case in a solution without its own StudyStep. */
    private static StudyFeature sweepStep(Model model, String container, String stored, String sweepType) {
        String study = model.sol(container).study();
        if (study == null || study.isEmpty() || !study.equals(model.sol(stored).study())) return null;
        if (!GridSpec.STUDY.equals(model.study(study).label())) return null;
        boolean foundSweep = false;
        boolean sensitivity = false;
        StudyFeature solveStep = null;
        for (String tag : model.study(study).feature().tags()) {
            StudyFeature feature = model.study(study).feature(tag);
            if (feature.getType().equals(sweepType)) foundSweep = true;
            else if (sweepType.equals("Parametric") && feature.getType().equals("Sensitivity")) sensitivity = true;
            else if (solveStep == null) solveStep = feature;
            else return null;
        }
        // Sensitivity augments the stationary solve in a virtual crack extension sweep.
        if (sensitivity && (solveStep == null || !solveStep.getType().equals("Stationary"))) return null;
        return foundSweep ? solveStep : null;
    }

    public static void main(String[] args) throws Exception {
        Model model = ModelUtil.loadCopy("submission", "solution.mph");
        Map<String, Set<String>> byField = new LinkedHashMap<>();
        Map<String, Set<String>> parameterStores = new LinkedHashMap<>();
        for (String tag : GridSpec.FIELDS) {
            byField.computeIfAbsent(tag, key -> new LinkedHashSet<>());
            parameterStores.computeIfAbsent(tag, key -> new LinkedHashSet<>());
        }
        boolean hasSolution = false;
        for (String tag : model.sol().tags()) {
            if (!model.sol(tag).isEmpty()) hasSolution = true;
            StudyFeature step = null;
            for (String feature : model.sol(tag).feature().tags()) {
                SolverFeature node = model.sol(tag).feature(feature);
                if (!node.isActive()) continue;
                if (node.getType().equals("StudyStep")) {
                    String study = node.getString("study");
                    step = GridSpec.STUDY.isEmpty() || model.study(study).label().equals(GridSpec.STUDY)
                        ? model.study(study).feature(node.getString("studystep")) : null;
                } else if (node.getType().equals("StoreSolution")) {
                    // The loss study stores FFT coefficients before combining their power.
                    if (step != null && step.getType().equals("TimeToFrequencyLosses")) continue;
                    String stored = node.getString("sol");
                    StudyFeature sourceStep = step;
                    if (sourceStep == null) sourceStep = sweepStep(model, tag, stored, "MaterialSweep");
                    if (sourceStep != null) record(model, sourceStep, stored, byField);
                    else record(model, sweepStep(model, tag, stored, "Parametric"), stored, parameterStores);
                }
            }
            record(model, step, tag, byField);
        }
        if (!hasSolution) {
            System.out.println("EXPORT_EMPTY_SOLUTION");
            return;
        }
        String[] solutions = new String[GridSpec.FIELDS.length];
        for (int i = 0; i < solutions.length; i++) {
            String field = GridSpec.FIELDS[i];
            Set<String> matches = byField.get(field);
            // The primary solution can already represent the last case of a sweep.
            if (matches.isEmpty() && GridSpec.OUTER_PARAMETERS[i].length > 0) {
                matches = parameterStores.get(field);
            }
            if (matches.size() != 1) {
                throw new IllegalStateException("Expected one matching solution for " + field + ": " + matches);
            }
            solutions[i] = matches.iterator().next();
        }
        SampleFields.sample(model, solutions, ".");
        // The wrapper verifies every field in the completed NPZ before acknowledging.
        String handshake = model.result().table().uniquetag("exportStatus");
        model.result().table().create(handshake, "Table");
        model.result().table(handshake).setTableData(new double[][]{{0, 0}});
        model.result().table(handshake).save("samples.ready.txt", true);
        long deadline = System.nanoTime() + java.util.concurrent.TimeUnit.MINUTES.toNanos(5);
        while (true) {
            model.result().table(handshake).importData("fields.verified.txt");
            double[][] status = model.result().table(handshake).getReal();
            if (status.length == 1 && status[0][0] == 1.0) break;
            if (System.nanoTime() > deadline) throw new IllegalStateException("Field archive was not verified");
            Thread.sleep(100);
        }
        model.result().table().remove(handshake);
        for (String tag : model.sol().tags()) {
            model.sol(tag).clearSolutionData();
            if (!model.sol(tag).isEmpty()) throw new IllegalStateException("Saved solution remains: " + tag);
        }
        model.save("mesh.mph");
        System.out.println("EXPORT_COMPLETE");
    }
}
