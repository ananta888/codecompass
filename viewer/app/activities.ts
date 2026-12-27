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
