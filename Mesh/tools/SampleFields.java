import com.comsol.model.*;
import com.comsol.model.util.*;
import java.util.Arrays;
import java.util.List;
/** Read saved solution fields at fixed physical points; never solve. */
public class SampleFields {

 // Sweep axes have physical units. An absolute tolerance would merge distinct
 // sub-femtocoulomb charges or femtosecond times with zero.
 static boolean matchesParameter(double value, double target) {
  return Double.isFinite(value) && Double.isFinite(target)
      && Math.abs(value - target) <= Math.abs(target) * 1e-9;
 }
 // An isolated outer branch stores these values separately from the inner sweep axis.
 static boolean outerMatches(SolverSequence solution, int field) {
  String[] required = GridSpec.OUTER_PARAMETERS[field];
  if (required.length == 0) return true;
  List<String> names = Arrays.asList(solution.getParamNames());
  double[] values = solution.getParamVals();
  for (int j = 0; j < required.length; j++) {
   int index = names.indexOf(required[j]);
   double target = GridSpec.OUTER_VALUES[field][j];
   if (index < 0 || index >= values.length || !matchesParameter(values[index], target)) return false;
  }
  return true;
 }
 // Match the saved physical state independently of the sweep order.
 static int innerIndex(Model model, String solution, String[] keys, double[] targets) {
  if (keys.length == 0) return -1;
  SolverSequence stored = model.sol(solution);
  List<String> names = Arrays.asList(stored.getPNames());
  int[] columns = new int[keys.length];
  for (int j = 0; j < keys.length; j++) {
   columns[j] = names.indexOf(keys[j]);
   if (columns[j] < 0)
    throw new IllegalStateException("Missing " + keys[j] + " in " + solution + ": " + names);
  }
  // Scalar studies expose a flat time/frequency/continuation list. Multi-parameter
  // studies expose the values of a complete tuple for each one-based solution.
  double[] scalarValues = names.size() == 1 ? stored.getPVals() : null;
  int count = scalarValues == null ? stored.getSize()[1] : scalarValues.length;
  int match = -1;
  for (int i = 0; i < count; i++) {
   double[] tuple = scalarValues == null ? stored.getPVals(i + 1) : new double[]{scalarValues[i]};
   if (tuple.length != names.size()) throw new IllegalStateException("Incomplete solution tuple");
   boolean matches = true;
   for (int j = 0; j < keys.length; j++) {
    double value = tuple[columns[j]];
    if (!matchesParameter(value, targets[j])) {
     matches = false;
     break;
    }
   }
   if (matches) {
    if (match >= 0) throw new IllegalStateException("Repeated solution state " + Arrays.toString(targets));
    match = i;
   }
  }
  if (match < 0) throw new IllegalStateException("Missing solution state " + Arrays.toString(targets));
  System.out.println("PARAMETERS=" + Arrays.toString(keys) + " VALUES=" + Arrays.toString(targets)
      + " INNER_SOLUTION=" + (match + 1));
  return match;
 }
 static void sample(Model m, String[] solutions, String output) throws Exception {
  int nx=GridSpec.SHAPE[0],ny=GridSpec.SHAPE[1],nz=GridSpec.SHAPE[2],n=nx*ny*nz;
  for(int f=0;f<GridSpec.FIELDS.length;f++) {
   String component = GridSpec.COMPONENTS[f];
   GeomSequence geometry = m.component(component).geom(GridSpec.GEOMETRIES[f]);
   if (!geometry.lengthUnit().replace("µ","u").replace("μ","u").equals(GridSpec.UNIT))
    throw new IllegalStateException("unit mismatch");
   int spaceDimension = geometry.getSDim();
   boolean planar = spaceDimension == 2;
   if (planar && (nz != 1 || GridSpec.LOW[2] != 0 || GridSpec.HIGH[2] != 0
       || GridSpec.ENTITY_DIMENSIONS[f] != 2))
    throw new IllegalStateException("Native 2D domain requires an XY grid with a singleton zero third axis");
   if (spaceDimension != 2 && spaceDimension != 3)
    throw new IllegalStateException("Unsupported native geometry dimension: " + spaceDimension);
   String sol=solutions[f];
   if (!outerMatches(m.sol(sol), f)) throw new IllegalStateException("Incorrect stored outer parameters for " + sol);
   if(m.sol(sol).isEmpty())throw new IllegalStateException("empty "+sol);
   m.result().dataset().create("fieldDataset","Solution");m.result().dataset("fieldDataset").set("solution",sol);
   // An unselected bare shell can otherwise evaluate the extra-dimension mesh.
   boolean bindGeometry = !component.equals("comp1")
       || (GridSpec.ENTITY_DIMENSIONS[f] == 2 && GridSpec.SELECTIONS[f].isEmpty());
   if (bindGeometry) m.result().dataset("fieldDataset").set("comp", component);
   if (!GridSpec.COORDINATE_FRAMES[f].isEmpty())
    m.result().dataset("fieldDataset").set("frametype", GridSpec.COORDINATE_FRAMES[f]);
   m.result().numerical().create("fieldSample","Interp");
   m.result().numerical("fieldSample").set("data","fieldDataset");
   String[] expressions = {GridSpec.EXPRESSIONS[f], "dom", "X", "Y", "Z"};
   String[] units = {GridSpec.UNITS[f], "1", "m", "m", "m"};
   if (planar) {
    expressions = geometry.isAxisymmetric()
        ? new String[]{GridSpec.EXPRESSIONS[f], "dom", "R", "Z"}
        : new String[]{GridSpec.EXPRESSIONS[f], "dom", "X", "Y"};
    units = new String[]{GridSpec.UNITS[f], "1", "m", "m"};
   }
   // Some saved sources name their material coordinates x/y/z (or r/z).
   if (GridSpec.LOWERCASE_MATERIAL_COORDINATES[f]) {
    for (int axis = 2; axis < expressions.length; axis++)
     expressions[axis] = expressions[axis].toLowerCase(java.util.Locale.ROOT);
   }
   m.result().numerical("fieldSample").set("expr", expressions);
   m.result().numerical("fieldSample").set("unit", units);
   m.result().numerical("fieldSample").set("coorderr","off");
   // Permit roundoff in on-surface interpolation; the XYZ check below still
   // rejects projection onto a different physical point.
   m.result().numerical("fieldSample").set("ext", GridSpec.EXTENTS[f]);
   if (GridSpec.ENTITY_DIMENSIONS[f] == 2)
    m.result().numerical("fieldSample").set("edim", 2);
   if (bindGeometry) {
    m.result().numerical("fieldSample").selection().geom(GridSpec.GEOMETRIES[f], GridSpec.ENTITY_DIMENSIONS[f]);
    m.result().numerical("fieldSample").selection().all();
   }
   if (!GridSpec.MATERIAL_SELECTIONS[f].isEmpty()) {
    if (!GridSpec.SELECTIONS[f].isEmpty())
     throw new IllegalStateException("Select material or named geometry, not both");
    int dimension = GridSpec.ENTITY_DIMENSIONS[f];
    int[] entities = m.component(component).material(GridSpec.MATERIAL_SELECTIONS[f]).selection().entities(dimension);
    if (entities.length == 0) throw new IllegalStateException("Material has no sampled geometric entities");
    m.result().numerical("fieldSample").selection().geom(GridSpec.GEOMETRIES[f], dimension);
    m.result().numerical("fieldSample").selection().set(entities);
   }
   if (!GridSpec.SELECTIONS[f].isEmpty())
    m.result().numerical("fieldSample").selection().named(GridSpec.SELECTIONS[f]);
   int selected = innerIndex(m, sol, GridSpec.STATE_PARAMETERS[f], GridSpec.STATE_VALUES[f]);
   if (selected >= 0)
    m.result().numerical("fieldSample").set("solnum", new int[]{selected + 1});
   double[][] rows=new double[n][2];int finite=0;
   for(int start=0;start<n;start+=8192) {
    int count=Math.min(8192,n-start);double[][] c=new double[spaceDimension][count];
    for(int q=0;q<count;q++){int p=start+q;int[] ijk={p/(ny*nz),(p/nz)%ny,p%nz};for(int d=0;d<spaceDimension;d++)c[d][q]=GridSpec.LOW[d]+(ijk[d]+.5)*(GridSpec.HIGH[d]-GridSpec.LOW[d])/GridSpec.SHAPE[d];}
    m.result().numerical("fieldSample").set("coord",c);double[][][] raw=m.result().numerical("fieldSample").getData();
    if(raw.length!=spaceDimension+2||raw[0].length<1||raw[0][0].length!=count)throw new IllegalStateException("field axes/solution count mismatch");
    if (selected >= 0 && raw[0].length != 1)
     throw new IllegalStateException("Expected one selected inner solution");
    int k = raw[0].length - 1;
    for (int q = 0; q < count; q++) {
     double value = raw[0][k][q], domain = raw[1][k][q];
     if (Double.isFinite(value)) {
      for (int d = 0; d < spaceDimension; d++) {
       double delta = raw[d + 2][k][q] - c[d][q] * GridSpec.SCALE;
       if (Double.isFinite(delta) && Math.abs(delta) <= 1e-10) continue;
       if (!GridSpec.MASK_PROJECTED_BOUNDARY_POINTS[f])
        throw new IllegalStateException("coordinate mismatch");
       // Interp may return a nearby edge point rather than the requested coordinates.
       value = Double.NaN;
       domain = Double.NaN;
       break;
      }
     }
     rows[start + q][0] = value;
     rows[start + q][1] = domain;
     if (Double.isFinite(value)) finite++;
    }
   }
   m.result().table().create("fieldTable","Table");m.result().table("fieldTable").setTableData(rows);m.result().table("fieldTable").save(output+"/"+GridSpec.FIELDS[f]+".txt",true);
   System.out.println("FIELD="+GridSpec.FIELDS[f]+" SOLUTION="+sol+" FINITE="+finite+" TOTAL="+n+" DOFS="+m.sol(sol).getU().length);
   m.result().table().remove("fieldTable");m.result().numerical().remove("fieldSample");m.result().dataset().remove("fieldDataset");
  }
  int elements=0;for(String mt:m.component(GridSpec.COMPONENTS[0]).mesh().tags())for(String t:m.component(GridSpec.COMPONENTS[0]).mesh(mt).getTypes()){int count=m.component(GridSpec.COMPONENTS[0]).mesh(mt).getNumElem(t);elements+=count;System.out.println("ELEMENTS="+mt+" "+t+" "+count);}
  if (elements == 0) {
   // Imported saved solutions may retain their computational mesh only in the solver.
   XmeshInfo mesh = m.sol(solutions[0]).xmeshInfo();
   for (String type : mesh.meshTypes()) {
    int[][] nodes = mesh.elements(type).nodes();
    if (nodes.length > 0 && nodes[0].length > 0) {
     elements = nodes[0].length;
     System.out.println("SAVED_MESH_ELEMENTS=" + type + " " + elements);
     break;
    }
   }
  }
  if(elements==0)throw new IllegalStateException("Empty submission mesh");
  System.out.println("SAMPLE_SUCCESS");
 }
}
