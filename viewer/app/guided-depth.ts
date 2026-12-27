// Curated, source-grounded study help, not a new Lean proof or a training claim.
export const depthKey='lean:Lib/General/Algebra/DepthBounds.lean:37::exists_monomial_max_norm_coeff';
const intros=[
 'Stell dir vor, du hast eine endliche Liste von Bausteinen. Du möchtest wissen, wie groß ein bestimmter Koeffizient werden kann. Statt alle möglichen Kombinationen einzeln zu prüfen, suchst du den stärksten zulässigen Baustein. Genau diesen Baustein liefert das Lemma.',
 'Ein Monom ist ein Produkt von Potenzen. Der Multiindex e speichert seine Exponenten; e.degree addiert sie. α bezeichnet den Koeffizienten, den wir untersuchen. Von allen Monomen bis zum Grad von α gibt es nur endlich viele. Deshalb existiert eines, das den größten Koeffizientenbetrag erreicht.',
 'Fixiere s und α. S ist der Wertebereich der Substitution, also eine Menge möglicher Reihen g. Untersucht wird die Norm des α-Koeffizienten von g·s. Der Satz behauptet mehr als ein Maximum unter Monomen: Ein e mit e.degree ≤ α.degree liefert zugleich eine obere Schranke für alle g aus S.',
 'Die Beweisidee zerfällt in zwei Teile: Das Maximum unter zulässigen Multiindizes existiert wegen der Endlichkeit. Anschließend wird für beliebiges g aus S der betrachtete Koeffizient nach Trunkierung als endliche Summe aus Monom-Beiträgen geschrieben. Die Normabschätzung reduziert diese Summe auf die maximale Beitragsnorm.',
 'Seien X und I endlich und h die gegebene Substitutionsstruktur. Für festes s, α und S als range der Komposition wählt Set.exists_max_image ein e aus der endlichen Menge {e | e.degree ≤ α.degree}. Ziel ist die uniforme Abschätzung ‖coeff α (g·s)‖ ≤ ‖coeff α ((e.prod (f · ^ ·))·s)‖ für g∈S. Dazu identifiziert die range-Gleichung g mit einem substituierten Element; Trunkierung bis zum relevanten Grad eliminiert irrelevante Terme. Die endliche Koeffizientensumme wird mit der im Lean-Quelltext verwendeten Normabschätzung und norm_mul_le_of_le auf das ausgewählte Maximum zurückgeführt.'
];
export function depthLesson(level:number){
 const i=Math.max(0,Math.min(4,level));
 return {intro:intros[i],steps:[
 {actor:'Ananta',text:'1. Endliche Kandidaten: Der Grad ist die Schranke. Deshalb kann Set.exists_max_image ein maximierendes e wählen; der Null-Multiindex zeigt, dass die Kandidatenmenge nicht leer ist.'},
 {actor:'Infinity',text:i<2?'2. Beispiel: Unter den Zahlen 2, 5 und 3 findet man 5 als Maximum. Das ist nur die Analogie zur endlichen Wahl, nicht der Beweis der Aussage über Reihen.':'2. Trunkieren: Für den α-Koeffizienten reichen die Terme bis zum erforderlichen Gesamtgrad. coeff_truncTotal_mul_truncTotal_eq_coeff_mul hält diesen Koeffizienten unverändert; die Substitutions-Trunkierung nutzt die Nullbedingung aus h.'},
 {actor:'Luna',text:i<2?'3. Prüfe den Unterschied: Das maximale Monom muss nicht gleich jedem g sein. Es soll nur für jedes g eine obere Schranke liefern.':'3. Prüfe den Schluss: Die range-Annahme verbindet g mit der Substitution. Die endliche Summe wird durch norm_sum_le_of_forall_le_of_nonneg und norm_mul_le_of_le abgeschätzt. Die Beweisdetails verbleiben im referenzierten Lean-Code; die Grafik ist keine Kernel-Prüfung.'}
 ],question:'Warum kann das Beweisverfahren zunächst ein maximierendes Monom wählen?',answers:['Weil die zulässigen Multiindizes endlich sind.','Weil alle Reihen g identisch sind.'],correct:0,feedback:'Endlichkeit und Nichtleere liefern das Maximum. Die Abschätzung für alle g benötigt danach die Substitutions-, Trunkierungs- und Normargumente.'};
}

