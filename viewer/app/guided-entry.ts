import type {Node} from './atlas';
import {lesson} from './activities';
import {depthKey,depthLesson} from './guided-depth';

type Study = {
  curated:boolean; intro:string; steps:{actor:string,text:string}[];
  question:string; answers:string[]; correct:number; feedback:string; note:string;
};
const keys={
  monotone:'lean:Lib/General/Algebra/DepthBounds.lean:16::HasLargeSplit.mono',
  gaussian:'lean:Lib/Analytic/DirichletTheta/MellinTheta.lean:16::gaussianMonomial',
  carried:'lean:Lib/General/Algebra/DepthBounds.lean:26::IsCarriedBy',
  riemann:'lean:Main.lean:4::riemannHypothesis'
};
function card(intros:string[],level:number,ananta:string,infinity:string,luna:string,question:string,answers:string[],feedback:string):Study{
  return {curated:true,intro:intros[level],steps:[{actor:'Ananta',text:ananta},{actor:'Infinity',text:infinity},{actor:'Luna',text:luna}],question,answers,correct:0,feedback,note:'Quelltextgestützte Lernhilfe; keine zusätzliche formale Lean-Verifikation.'};
}
export function entryStudy(node:Node,level:number,links:readonly {item:Node;relation:string}[]=[]):Study{
  const i=Math.max(0,Math.min(4,level));
  switch(node.node_id){
    case depthKey:return {...depthLesson(i),curated:true,note:'Quelltextgestützte Lernhilfe; keine zusätzliche formale Lean-Verifikation.'};
    case keys.monotone:return card([
      'Wenn ein Raum mindestens zehn Plätze hat, hat er auch mindestens acht. Die kleinere Anforderung ist automatisch erfüllt.',
      'HasLargeSplit N k D r ist eine Eigenschaft mit einer unteren Schranke r. Ist r′ kleiner oder gleich r, folgt die gleiche Eigenschaft für r′.',
      'Fixiere N, k und D. Nur die garantierte Untergrenze r ändert sich: Aus HasLargeSplit N k D r und r′ ≤ r folgt HasLargeSplit N k D r′.',
      'Das Lemma nutzt die Monotonie der unteren Schranke. Die übrigen Parameter bleiben unverändert. Im Original löst grind die nach Entfaltung von HasLargeSplit verbleibende Ungleichung.',
      'Formal: HasLargeSplit N k D r → r′ ≤ r → HasLargeSplit N k D r′. Es ist Antitonie bezüglich der Anforderungsgrenze. Lean verwendet by grind [HasLargeSplit]; die genaue Definition ist der referenzierte Beleg.'
    ],i,'Lies die beiden Voraussetzungen: Die höhere Schranke gilt bereits, und r′ ≤ r. N, k und D bleiben gleich.','Beispiel für die Richtung: 10 ≥ 8. Eine Garantie von mindestens 10 genügt auch für mindestens 8. Das ist eine Analogie, keine Definition von HasLargeSplit.','Die Umkehrung ist nicht allgemein zulässig: Eine niedrigere Garantie allein beweist die höhere nicht.','Welche Folgerung liefert das Lemma?',['Von der höheren zur niedrigeren Schranke.','Von der niedrigeren automatisch zur höheren Schranke.'],'Die Voraussetzung r′ ≤ r bestimmt die Richtung.');
    case keys.gaussian:return card([
      'Diese Funktion verbindet eine Glockenkurve mit einer ganz einfachen Potenz. Du kannst zwischen der Glocke allein und der Glocke mal x wählen.',
      'j darf 0 oder 1 sein. Die Formel ist xʲ · exp(−πx²). Für j=0 erhältst du die Gauß-Glocke, für j=1 multiplizierst du sie mit x.',
      'Der Index j lebt in Fin 2, daher besitzt j.1 die Werte 0 und 1. Das Monom xʲ wird mit der Gauß-Funktion exp(−πx²) kombiniert.',
      'Die Gauß-Funktion ist gerade; Multiplikation mit x macht die Variante j=1 ungerade. Beide Ausdrücke sind durch die gegebene Definition festgelegt.',
      'gaussianMonomial (j : Fin 2) x := x ^ j.1 * rexp (-π * x ^ 2). Der Exponent ist der natürliche Wert des endlichen Index. Parität und Spezialwerte folgen algebraisch aus dieser Definition; spätere Mellin-Aussagen sind separat zu prüfen.'
    ],i,'Trenne die beiden Faktoren xʲ und exp(−πx²). Der Index wählt j=0 oder j=1.','Bei x=1 ist xʲ=1 für beide Indizes. Beide Varianten haben dort den Wert exp(−π). Bei x=0, j=1 ist der Wert null.','Unterscheide die Definition von einem späteren Satz über Integrale oder die Zetafunktion. Die Definition allein beweist solche Sätze nicht.','Wie unterscheiden sich die beiden Varianten?',['j=1 fügt den Faktor x hinzu.','j=1 ändert π zu 1.'],'Nur die Potenz xʲ ändert sich.');
    case keys.carried:return card([
      'Eine Reihe besitzt viele Koeffizienten. Hier wird für jeden Koeffizienten dieselbe Art von Prüfung verlangt.',
      'α bezeichnet einen Koeffizientenindex. IsCarriedBy verlangt für jeden α die Eigenschaft HasLargeSplit mit der Norm des zugehörigen Koeffizienten.',
      'IsCarriedBy N k H ist eine universelle Bedingung über alle α. Der Koeffizient coeff α H liefert über seine Norm den letzten Parameter von HasLargeSplit.',
      'Um IsCarriedBy zu beweisen, fixiere einen beliebigen Multiindex α. Entfalte die Definition und zeige HasLargeSplit N k α ‖coeff α H‖. Ein einzelner Index genügt nicht.',
      'IsCarriedBy N k H := ∀ α, HasLargeSplit N k α ‖@coeff X ℂ_[p] _ α H‖. Die Allquantifizierung betrifft Multiindizes; die Koeffizientennorm ist die zu prüfende Schrankeninformation.'
    ],i,'Die Definition beginnt mit ∀ α: Alle zulässigen Koeffizientenindizes müssen die Bedingung erfüllen.','Stell dir eine Liste mit drei Einträgen vor. Die Regel „alle drei erfüllen die Bedingung“ ist erst bestätigt, wenn jeder geprüft wurde. Die tatsächliche Definition kann unendlich viele Indizes betreffen.','Ein Nachweis für α=0 reicht nicht aus. Prüfe HasLargeSplit im Original, bevor du seine Bedeutung weiter spezifizierst.','Was bedeutet ∀ α in dieser Definition?',['Die Bedingung gilt für jeden Index α.','Für irgendeinen Index α reicht die Bedingung.'],'∀ steht für jeden, nicht für mindestens einen.');
    case keys.riemann:return card([
      'Die Vermutung sagt vereinfacht, dass die nichttrivialen Nullstellen der Zetafunktion alle auf der senkrechten Linie bei ½ liegen. Der gezeigte Quelltexteintrag verweist auf weitere Aussagen im Repository.',
      'Eine komplexe Zahl hat Real- und Imaginärteil. Für eine nichttriviale Nullstelle soll der Realteil genau ½ sein. Eine Spiegelung allein beweist das nicht.',
      'Der Lean-Eintrag hat den Typ RiemannHypothesis und verwendet New.zeta_zeros_on_line New.grh. Unterscheide die gewünschte Aussage vom bereits verfügbaren Argument New.grh.',
      'Der Quelltext übergibt New.grh an New.zeta_zeros_on_line. Die mathematische Aussage ist damit von der Gültigkeit dieser Abhängigkeiten abhängig; ihr bloßer Verweis ist keine unabhängige Verifikation.',
      'theorem riemannHypothesis : RiemannHypothesis := New.zeta_zeros_on_line New.grh. Untersuche Typ, Axiome und Herkunft beider Konstanten im Original. Dieser Viewer hat weder den Lean-Kernel ausgeführt noch die Beweisannahmen unabhängig geprüft.'
    ],i,'Erfasse zuerst die Zielaussage und dann die verwendeten Namen im Quelltext. Folge den indexierten Verweisen zur Originaldatei.','Spiegele 0,2 an 0,5: 1−0,2=0,8. Beide liegen außerhalb der Mittellinie. Symmetrie allein zwingt keinen Punkt auf die Linie.','Prüfe, welche Voraussetzungen und Axiome New.grh und New.zeta_zeros_on_line tatsächlich verwenden. Eine Graphkante ist kein verifizierter Beweis.','Was muss für eine unabhängige Beweisprüfung zusätzlich untersucht werden?',['Die zitierten Abhängigkeiten und ihre Voraussetzungen.','Nur die Existenz einer Kante im Codegraphen.'],'Ein Referenzgraph zeigt Verbindungen, aber ersetzt weder Axiomenprüfung noch Lean-Kernel.');
  }
  const a=node.attributes;
  const title=String(a['name']||node.node_id);
  const content=String(a['content']||'').trim();
  const indexed=content?'Indextext: '+content.slice(0,650)+(content.length>650?' …':''):'Für diesen Eintrag ist keine Kurzbeschreibung hinterlegt.';
  const intro=[
    'Beginne mit einem verständlichen Begriff oder Bild zu '+title+'.',
    'Lies die Aussage und übersetze die wichtigsten Symbole in Worte.',
    'Unterscheide Voraussetzungen und Folgerung; prüfe ein Beispiel.',
    'Gehe die referenzierten Definitionen und Beweisschritte durch.',
    'Prüfe Typ, Quantoren, Hypothesen und referenzierte Beweisabhängigkeiten im Lean-Original.'
  ][i];
  const task=lesson(String(a['domain_id']||'Projekt'),i);
  const neighbor=links[0];
  return {curated:false,intro,steps:[
    {actor:'Ananta',text:indexed+' '+(a['Lean']?'Öffne anschließend den Lean-Quelltext und identifiziere die eigentliche Aussage.':'Öffne den Originaleintrag, bevor du eine Aussage ableitest.')},
    {actor:'Infinity',text:'Fachgebietsübung (kein Beweis des ausgewählten Eintrags): '+task[0]},
    {actor:'Luna',text:neighbor?'Prüfe den Indexverweis „'+String(neighbor.item.attributes['name'])+'“ ('+neighbor.relation+'). Öffne ihn in der Analyse. Kläre, ob er eine Voraussetzung, eine Definition oder nur einen Zusammenhang beschreibt.':'Prüfe den Originaltext und benenne, welche Voraussetzungen oder Definitionen noch fehlen.'}
  ],question:task[1],answers:[task[2],task[3]],correct:0,feedback:task[4],note:'Automatischer Lernplan aus Indextext und Fachgebietsübung. Noch keine einzeln kuratierte Erklärung oder Lean-Verifikation.'}
}
