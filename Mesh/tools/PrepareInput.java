import com.comsol.model.*;
import com.comsol.model.util.*;
import java.util.*;
/** Produce an unsolved input from a local copy of an upstream model, without solving. */
public class PrepareInput {
 static void clearLog(SolverFeature f) {
  for(String p:f.properties())if(p.equals("keeplog"))f.set(p,false);
  for(String t:f.feature().tags())clearLog(f.feature(t));
 }
 public static void main(String[] args) throws Exception {
  Model m=ModelUtil.loadCopy("input","source.mph");
  // Recreating a mesh can reset the mesh selected by a study step.
  Map<StudyFeature, String[]> meshLinks = new LinkedHashMap<>();
  for (String study : m.study().tags()) {
   for (String tag : m.study(study).feature().tags()) {
    StudyFeature step = m.study(study).feature(tag);
    if (step.hasProperty("mesh")) {
     meshLinks.put(step, step.getStringArray("mesh"));
    }
   }
  }
  for(String c:m.component().tags()) {
   System.out.println("COMPONENT="+c);
   for(String g:m.component(c).geom().tags()) {
    System.out.println("GEOMETRY="+g);
    System.out.println("ENTITIES="+Arrays.toString(m.component(c).geom(g).measureFinal().getNEntities()));
    System.out.println("BOUNDS="+Arrays.toString(m.component(c).geom(g).measureFinal().getBoundingBox()));
   }
   System.out.println("PHYSICS="+Arrays.toString(m.component(c).physics().tags()));
   for(String tag:m.component(c).mesh().tags()) {
    // A surface mesh can be the CAD geometry for a separate volume mesh.
    if (m.component(c).mesh(tag).isGeometry()) continue;
    // Physics-generated extra dimensions own their geometry and mesh sequence.
    // Replacing that sequence invalidates the geometry when the model is saved.
    if (c.endsWith("_xdim") && tag.equals(c)
        && Arrays.asList(m.component(c).geom().tags()).contains(c)
        && m.component(c).physics().tags().length == 0) {
     m.component(c).mesh(tag).clearMesh();
     continue;
    }
    m.component(c).mesh().remove(tag);m.component(c).mesh().create(tag);
    System.out.println("EMPTY_MESH="+tag+" "+Arrays.toString(m.component(c).mesh(tag).getTypes()));
   }
  }
  for (Map.Entry<StudyFeature, String[]> link : meshLinks.entrySet()) {
   link.getKey().set("mesh", link.getValue());
  }
  System.out.println("STUDIES="+Arrays.toString(m.study().tags()));
  for(String s:m.sol().tags()) {System.out.println("SOLUTION="+s);for(String t:m.sol(s).feature().tags())clearLog(m.sol(s).feature(t));m.sol(s).clearSolutionData();}
  for(String t:m.result().tags())m.result().remove(t);
  for(String t:m.result().numerical().tags())m.result().numerical().remove(t);
  for(String t:m.result().table().tags())m.result().table().remove(t);
  for(String t:m.result().export().tags())m.result().export().remove(t);
  for(String t:m.result().dataset().tags())m.result().dataset().remove(t);
  m.result().dataset().create("dset1","Solution");
  String[] retainedSolutions = m.sol().tags();
  if (retainedSolutions.length > 0) {
   String displaySolution = Arrays.asList(retainedSolutions).contains("sol1") ? "sol1" : retainedSolutions[0];
   m.result().dataset("dset1").set("solution",displaySolution);
  }
  m.clearThumbnail();
  m.resetHist();
  m.label("model.mph");
  m.save("model.mph");

  System.out.println("PREPARE_SUCCESS");
 }
}
