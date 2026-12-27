// Introductory exercises are separate from the selected Lean statements.
type Task=[example:string,question:string,correct:string,other:string,reason:string];
const tasks:Record<string,Task>={
 'Projekt':['Die weiße Linie läuft durch die Täler. Tippe auf „Nullstelle“, um einen Tiefpunkt zu besuchen.','Welchen Wert hat |ζ| an einer Nullstelle?','0','1','Eine Nullstelle hat den Funktionswert null. Auch sein Betrag ist null.'],
 'Analysis':['Vergleiche σ = 0,3 und σ = 0,7. Beide sind gleich weit von der weißen Linie bei 0,5 entfernt.','Wie weit ist 0,3 von 0,5 entfernt?','0,2','0,8','0,5 minus 0,3 ergibt 0,2.'],
 'Arithmetik':['7 hat nur die positiven Teiler 1 und 7. Bei 9 kommt die 3 dazu.','Welche Zahl ist eine Primzahl?','7','9','7 hat genau zwei positive Teiler. 9 ist 3 mal 3.'],
 'Algebra':['Stell dir 3 Beutel mit je 2 roten und 4 gelben Kugeln vor. Du kannst erst pro Beutel oder erst pro Farbe zählen.','Was ergibt 3 mal (2 + 4)?','18','10','3 mal 6 ist 18. Auch 3 mal 2 plus 3 mal 4 ist 18.'],
 'Geometrie':['Falte eine Strecke von 0 bis 1 in der Mitte. 0,3 liegt jetzt genau auf 0,7.','Wo landet 0,3 bei Spiegelung um 0,5?','0,7','0,8','Beide Punkte haben den Abstand 0,2 zur Mitte.'],
 'Grundlagen':['Bei der Funktion x minus 4 wird aus der Eingabe 4 die Ausgabe 0.','Welche Eingabe macht x minus 4 zu null?','4','0','4 minus 4 ist null.'],
 'Schluss':['Ein Beispiel kann eine Vermutung stützen. Drei gefundene Nullstellen geben noch keine Garantie für alle anderen.','Beweisen drei Beispiele die Aussage für alle Nullstellen?','Nein','Ja','Dazu müsste das Argument jede mögliche Nullstelle erfassen.'],
 'Konstruktion':['Starte mit 1 und verdopple in jedem Schritt. So entstehen 1, 2, 4 und 8.','Was folgt auf 8 beim Verdoppeln?','16','10','8 plus 8 ergibt 16.'],
 'Darstellungen':['Eine Vierteldrehung kannst du als Bewegung oder als Änderung von Koordinaten beschreiben.','Wie viele Vierteldrehungen ergeben einen vollen Kreis?','4','2','Viermal 90 Grad ergibt 360 Grad.'],
 'Lokale Theorie':['Untersuche die Zahl 12 nur mit Blick auf die Primzahl 2. Teile 12 durch 2 und dann 6 durch 2. Die 3 bleibt übrig.','Wie oft ist 12 ohne Rest nacheinander durch 2 teilbar?','Zweimal','Dreimal','12 wird zu 6 und dann zu 3. 3 ist ungerade.']
};
export function activity(domain:string):Task{return Object.hasOwn(tasks,domain)?tasks[domain]:tasks['Projekt']}

const deeper:Record<string,Task>={
 Analysis:['Spiegelung an der kritischen Geraden bildet σ auf 1 − σ ab.','Erzwingt diese Symmetrie, dass jede Nullstelle auf der Geraden liegt?','Nein','Ja','Ein symmetrisches Paar kann abseits der Achse liegen.'],
 Arithmetik:['Für Primzahlen p folgt aus p ∣ ab, dass p mindestens einen Faktor teilt.','Gilt das für 6 bei 2 mal 3?','Nein','Ja','6 teilt das Produkt, aber keinen der Faktoren.'],
 Algebra:['Das Produkt zweier Zahlen kann in einem Restklassenring null sein.','Ist 2 mal 3 modulo 6 gleich null?','Ja','Nein','6 ist durch 6 teilbar. Beide Faktoren sind modulo 6 ungleich null.'],
 Geometrie:['Eine Spiegelung erhält Längen und kehrt die Orientierung der Ebene um.','Welche Determinante hat die lineare Spiegelung an einer Geraden in der Ebene?','−1','1','In Achsenrichtung bleibt der Eigenwert 1, senkrecht dazu ist er −1.'],
 Grundlagen:['Eine Implikation erlaubt den kontrapositiven Schluss.','Was folgt aus A → B und ¬B?','¬A','A','A würde B liefern und damit einen Widerspruch.'],
 Schluss:['Eine Näherung kann Fehler enthalten.','Genügt ein beliebig kleiner, fester numerischer Fehler für exakte Gleichheit reeller Zahlen?','Nein','Ja','Ein positiver Fehler lässt auch verschiedene Werte zu.'],
 Konstruktion:['Bei Rekursion über natürliche Zahlen kann das Argument in jedem Schritt kleiner werden.','Kann eine streng fallende Folge natürlicher Zahlen unendlich sein?','Nein','Ja','Nach spätestens dem Startwert an Abnahmen ist null erreicht.'],
 Darstellungen:['Eine Gruppendarstellung respektiert die Multiplikation.','Worauf wird das neutrale Element abgebildet?','Identität','Nullabbildung auf einem Raum positiver Dimension','Das Bild muss das neutrale Element der Zielgruppe sein.'],
 'Lokale Theorie':['Die p-adische Bewertung zählt Primfaktoren mit Vielfachheit.','Wie groß ist die 2-adische Bewertung von 12 mal 8?','5','6','Die Bewertungen 2 und 3 addieren sich.'],
 Projekt:['Eine Nullstelle der Zetafunktion ist auch eine Nullstelle ihres Betrags.','Beweist ein Messwert nahe null eine exakte Nullstelle?','Nein','Ja','Ein Wert nahe null kann positiv sein.']
};
export function lesson(domain:string,level:number):Task{
 const base=activity(domain);
 if(level===0)return base;
 if(level===1)return [base[0],base[1]+' Begründe deine Wahl.',base[2],base[3],base[4]];
 const task=Object.hasOwn(deeper,domain)?deeper[domain]:deeper['Projekt'];
 const goal=['','','Erkläre die Regel.','Benenne die nötigen Voraussetzungen.','Formuliere die Aussage mit präzisen Quantoren und skizziere einen Lean-Beweis.'][level];
 return [task[0]+' '+goal,task[1]+' '+goal,task[2],task[3],task[4]]
}
