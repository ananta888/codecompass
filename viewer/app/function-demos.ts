import {magnitude,zeros} from './zeta';
export type Kind='sum'|'gaussian'|'zeta'|'threshold'|'square'|'difference'|'product'|'absolute'|'sine'|'exponential'|'derivative'|'integral'|'complex'|'ratio'|'power'|'logarithm'|'determinant'|'dot'|'norm'|'pythagoras'|'variance'|'probability'|'conditional'|'linear'|'quadratic'|'sector'|'sqrt';
export const explanation:Record<Kind,string>={sum:'Die Höhe entspricht der Summe zweier Zahlen: Positive und negative Werte können sich aufheben. Gleiche Summen bilden parallele Linien auf der Ebene.',gaussian:'Bei j=0 siehst du die symmetrische Glocke. Bei j=1 ändert die Multiplikation mit x das Vorzeichen links von null. Die zwei Kurven sind getrennte diskrete Fälle.',zeta:'σ ist der Realteil, t der Imaginärteil. Die Höhe zeigt den Betrag. Ein tiefer Messpunkt nahe null ist ein numerisches Beispiel, keine allgemeine Aussage.',threshold:'Die Höhe zeigt, wie viel Garantie G über oder unter einer verlangten Grenze r liegt. Hebe r an und beobachte den Abstand.',difference:"Eine Differenz misst einen gerichteten Abstand. Eine gleiche Erhöhung beider Eingaben lässt die Differenz unverändert.",product:"Das Vorzeichen hängt von beiden Faktoren ab; auf den Achsen ist das Produkt null.",absolute:"Der Betrag der Differenz misst einen nichtnegativen Abstand. Auf der Diagonalen x=y ist der Abstand null.",sine:"Die zweite Variable verschiebt die Phase. Die Höhe bleibt zwischen −1 und 1.",exponential:"Bei b>1 wächst bˣ; bei 0<b<1 fällt die Funktion.",derivative:"Differenzenquotienten der Funktion g(x)=x² nähern sich für kleine von null verschiedene h der Steigung 2x. Bei h=0 ist die stetige algebraische Fortsetzung dargestellt.",integral:"Das bestimmte Integral der Funktion g(t)=t ist eine vorzeichenbehaftete Fläche.",complex:"x und y sind Real- und Imaginärteil; der Betrag ist der Abstand zum Ursprung.",ratio:"Bei festem positivem Zähler führt ein größerer positiver Nenner zu einem kleineren Quotienten.",power:"Nur die drei ganzzahligen Exponenten sind Teil des Beispiels; bei negativem x bestimmen gerade und ungerade Exponenten das Vorzeichen.",logarithm:"(x,b)=>Math.log(x)/Math.log(b)",determinant:"(x,y)=>x*y-1",dot:"(x,y)=>x*y+1",norm:"(x,y)=>Math.hypot(x,y)",pythagoras:"(a,b)=>Math.hypot(a,b)",variance:"(x,y)=>(x-y)**2/4",probability:"(p,q)=>p*q",conditional:"(p,q)=>p/q",linear:"(x,m)=>m*x+1",quadratic:"(x,a)=>a*x*x",sector:"(r,t)=>Math.PI*r*r*t/360",sqrt:"(x,y)=>Math.sqrt(x+y)",square:'Die Höhe wächst mit den Quadraten beider Eingaben; sie ist am Ursprung am niedrigsten. Dies ist ein allgemeines Funktionsbeispiel, keine Behauptung über den ausgewählten Artikel.'};
export type Demo={name:string,formula:string,x:[number,number],y:[number,number],labels:[string,string],start:[number,number],question:string,answers:[string,string],correct:number,feedback:string,f:(x:number,y:number)=>number};
export const demos:Record<Kind,Demo>={
 sum:{name:'Addition',formula:'f(x, y) = x + y',x:[-3,3],y:[-3,3],labels:['x','y'],start:[1,2],question:'Wenn x um 1 wächst und y gleich bleibt, was passiert mit der Summe?',answers:['Sie wächst um 1.','Sie verdoppelt sich immer.'],correct:0,feedback:'Die Höhe verändert sich linear: (x+1)+y = (x+y)+1.',f:(x,y)=>x+y},
 gaussian:{name:'Gauß-Glocke',formula:'f(x, j) = xʲ · exp(−πx²), j ∈ {0, 1}',x:[-2,2],y:[0,1],labels:['x','j'],start:[.5,0],question:'Was passiert bei x = 0, wenn j von 0 auf 1 wechselt?',answers:['Der Wert wird 0.','Der Wert bleibt 1.'],correct:0,feedback:'j=0 liefert exp(0)=1; j=1 multipliziert mit 0. Nur die beiden ganzzahligen j-Werte sind Teil der Definition.',f:(x,j)=>(j===0?1:x)*Math.exp(-Math.PI*x*x)},
 zeta:{name:'Riemannsche Zetafunktion',formula:'f(σ, t) = |ζ(σ + it)| (Näherung)',x:[0,1],y:[10,28],labels:['σ','t'],start:[.5,zeros[0]],question:'Beweisen drei gemessene Nullstellen auf σ = ½ die Riemannsche Vermutung?',answers:['Nein, nur diese Beispiele.','Ja, alle Nullstellen sind damit geprüft.'],correct:0,feedback:'Eine numerische Messung im Ausschnitt ist kein Beweis über sämtliche Nullstellen.',f:magnitude},
 threshold:{name:'Monotone Schranke',formula:'f(G, r) = G − r (Illustration)',x:[0,10],y:[0,10],labels:['Garantie G','Grenze r'],start:[8,5],question:'Bei einer Garantie G = 8: Erfüllt sie auch die kleinere Anforderung r = 5?',answers:['Ja, denn 8 ≥ 5.','Nein, weil 8 ≠ 5.'],correct:0,feedback:'Eine stärkere Garantie erfüllt die schwächere Anforderung. Die Fläche illustriert die Richtung, nicht die Definition von HasLargeSplit.',f:(x,y)=>x-y},
 difference:{name:"Subtraktion",formula:"f(x, y) = x − y",x:[-3, 3],y:[-3, 3],labels:["x", "y"],start:[1, 0],question:"Was passiert, wenn beide Zahlen um 1 wachsen?",answers:["Die Differenz bleibt gleich.", "Die Differenz wächst um 2."],correct:0,feedback:"(x+1)−(y+1)=x−y.",f:(x,y)=>x-y},
 product:{name:"Multiplikation",formula:"f(x, y) = x · y",x:[-3, 3],y:[-3, 3],labels:["x", "y"],start:[2, 1],question:"Welches Vorzeichen hat das Produkt zweier negativer Zahlen?",answers:["Positiv.", "Negativ."],correct:0,feedback:"(−2)·(−1)=2.",f:(x,y)=>x*y},
 absolute:{name:"Abstand und Betrag",formula:"f(x, y) = |x − y|",x:[-3, 3],y:[-3, 3],labels:["x", "y"],start:[2, -1],question:"Wann ist der Abstand null?",answers:["Genau wenn x=y.", "Nur wenn beide Zahlen 0 sind."],correct:0,feedback:"|x−y|=0 genau dann, wenn x=y.",f:(x,y)=>Math.abs(x-y)},
 sine:{name:"Sinus und Phasenverschiebung",formula:"f(x, φ) = sin(x + φ)",x:[-6.3, 6.3],y:[-3.2, 3.2],labels:["x", "Phase φ"],start:[0, 0],question:"Kann die Höhe durch eine Phasenverschiebung größer als 1 werden?",answers:["Nein.", "Ja."],correct:0,feedback:"Die Phase verschiebt den Sinus, nicht seine Amplitude.",f:(x,y)=>Math.sin(x+y)},
 exponential:{name:"Exponentialfunktion",formula:"f(x, b) = bˣ, b > 0",x:[-2, 2],y:[0.5, 3],labels:["x", "Basis b"],start:[1, 2],question:"Was ist b⁰ für jede positive Basis?",answers:["1.", "0."],correct:0,feedback:"b⁰=1 für jede Basis b>0.",f:(x,b)=>b**x},
 derivative:{name:"Steigung einer Parabel",formula:"Dₕ(x) = ((x+h)²−x²)/h = 2x+h (h≠0); D₀(x)=2x",x:[-3, 3],y:[-2, 2],labels:["x", "Schritt h"],start:[1, 1],question:"Welche Steigung ergibt sich bei x=1 im Grenzfall h→0?",answers:["2.", "1."],correct:0,feedback:"Die Differenzenquotienten gehen gegen 2x, also gegen 2.",f:(x,h)=>2*x+h},
 integral:{name:"Orientiertes Integral",formula:"f(a, b) = ∫ₐᵇ t dt = (b²−a²)/2",x:[-3, 3],y:[-3, 3],labels:["Grenze a", "Grenze b"],start:[0, 2],question:"Was passiert bei Vertauschung der Integrationsgrenzen?",answers:["Das Vorzeichen kehrt sich um.", "Der Wert bleibt immer gleich."],correct:0,feedback:"∫ₐᵇ = −∫ᵦᵃ, auch bei negativen Grenzen.",f:(a,b)=>(b*b-a*a)/2},
 complex:{name:"Komplexer Betrag",formula:"f(x, y) = |x+iy| = √(x²+y²)",x:[-3, 3],y:[-3, 3],labels:["Realteil x", "Imaginärteil y"],start:[1, 2],question:"Was passiert beim Spiegeln an der reellen Achse?",answers:["Der Betrag bleibt gleich.", "Der Betrag wird negativ."],correct:0,feedback:"Konjugation ändert das Vorzeichen von y, nicht den Abstand.",f:(x,y)=>Math.hypot(x,y)},
 ratio:{name:"Quotient mit positivem Nenner",formula:"f(x, y) = x/y, y > 0",x:[0, 6],y:[0.5, 4],labels:["Zähler x", "Nenner y"],start:[4, 1],question:"Was passiert bei festem positivem Zähler und doppeltem Nenner?",answers:["Der Quotient halbiert sich.", "Er verdoppelt sich."],correct:0,feedback:"x/(2y)=(x/y)/2.",f:(x,y)=>x/y},
 power:{name:"Ganzzahlige Potenzen",formula:"f(x, n) = xⁿ, n ∈ {1, 2, 3}",x:[-2, 2],y:[1, 3],labels:["x", "n"],start:[-1.5, 2],question:"Welcher Exponent macht xⁿ für negatives x positiv?",answers:["n=2.", "n=3."],correct:0,feedback:"Ein gerader Exponent entfernt das Vorzeichen; ein ungerader erhält es.",f:(x,n)=>x**n},
 logarithm:{"name":"Logarithmus mit positiver Basis","formula":"f(x, b) = log_b(x) = ln(x)/ln(b), b ≥ 2","x":[0.25,8],"y":[2,5],"labels":["x","Basis b"],"start":[4,2],"question":"Was bedeutet log₂(4)?","answers":["Eine 2, denn 2²=4.","Eine 8, denn 2·4=8."],"correct":0,"feedback":"Der Logarithmus fragt nach dem Exponenten, nicht nach dem Produkt.",f:(x,b)=>Math.log(x)/Math.log(b)},
 determinant:{"name":"Determinante einer 2×2-Matrix","formula":"det([[x, 1], [1, y]]) = x·y − 1","x":[-3,3],"y":[-3,3],"labels":["x","y"],"start":[2,2],"question":"Was bedeutet det=0 für diese Matrix?","answers":["Sie ist nicht invertierbar.","Sie ist immer die Einheitsmatrix."],"correct":0,"feedback":"Eine quadratische Matrix ist genau dann invertierbar, wenn ihre Determinante ungleich null ist.",f:(x,y)=>x*y-1},
 dot:{"name":"Skalarprodukt zweier Vektoren","formula":"f(x,y) = (x,1) · (y,1) = xy + 1","x":[-3,3],"y":[-3,3],"labels":["x","y"],"start":[2,1],"question":"Was bedeutet ein Skalarprodukt von null für diese beiden von null verschiedenen Vektoren?","answers":["Sie stehen senkrecht aufeinander.","Sie sind gleich lang."],"correct":0,"feedback":"Zwei von null verschiedene Vektoren sind orthogonal, wenn ihr Skalarprodukt null ist.",f:(x,y)=>x*y+1},
 norm:{"name":"Euklidische Länge","formula":"f(x, y) = ||(x,y)||₂ = √(x²+y²)","x":[-3,3],"y":[-3,3],"labels":["x","y"],"start":[1,0],"question":"Was passiert mit der Länge, wenn beide Komponenten verdoppelt werden?","answers":["Sie verdoppelt sich.","Sie vervierfacht sich."],"correct":0,"feedback":"Die euklidische Norm ist homogen: ||2v||₂=2||v||₂.",f:(x,y)=>Math.hypot(x,y)},
 pythagoras:{"name":"Hypotenuse eines rechtwinkligen Dreiecks","formula":"c(a,b) = √(a²+b²)","x":[0,6],"y":[0,6],"labels":["Kathete a","Kathete b"],"start":[3,4],"question":"Wie lang ist die Hypotenuse bei a=3 und b=4?","answers":["5.","7."],"correct":0,"feedback":"3²+4²=9+16=25; √25=5.",f:(a,b)=>Math.hypot(a,b)},
 variance:{"name":"Varianz zweier gleich gewichteter Werte","formula":"Var(x,y) = ((x−y)²)/4","x":[-3,6],"y":[-3,6],"labels":["Wert x","Wert y"],"start":[0,4],"question":"Wann haben zwei gleich gewichtete Werte keine Streuung?","answers":["Wenn sie gleich sind.","Wenn einer davon null ist."],"correct":0,"feedback":"Die beiden Werte haben dann denselben Mittelwert und jede Abweichung ist null.",f:(x,y)=>(x-y)**2/4},
 probability:{"name":"Gemeinsame unabhängige Ereignisse","formula":"P(A∩B) = p·q (Unabhängigkeit)","x":[0,1],"y":[0,1],"labels":["P(A)","P(B)"],"start":[0.5,0.4],"question":"Wann dürfen wir die Einzelwahrscheinlichkeiten direkt multiplizieren?","answers":["Bei unabhängigen Ereignissen.","Immer, auch ohne Unabhängigkeit."],"correct":0,"feedback":"Die Produktregel in dieser Form setzt Unabhängigkeit voraus.",f:(p,q)=>p*q},
 conditional:{"name":"Bedingte Wahrscheinlichkeit","formula":"P(A | B) = P(A∩B)/P(B)","x":[0,0.4],"y":[0.4,1],"labels":["P(A∩B)","P(B)"],"start":[0.2,0.5],"question":"Darf die gemeinsame Wahrscheinlichkeit größer als P(B) sein?","answers":["Nein; A∩B ist Teil von B.","Ja, wenn B selten ist."],"correct":0,"feedback":"Die Regel fordert P(B)>0 und P(A∩B)≤P(B). Der gezeigte Bereich erfüllt beides.",f:(p,q)=>p/q},
 linear:{"name":"Lineare Funktion mit veränderlicher Steigung","formula":"f(x,m) = m·x + 1","x":[-3,3],"y":[-3,3],"labels":["x","Steigung m"],"start":[2,1],"question":"Welcher Wert gilt bei x=0, unabhängig von m?","answers":["1.","0."],"correct":0,"feedback":"Der feste Achsenabschnitt ist 1.",f:(x,m)=>m*x+1},
 quadratic:{"name":"Parabel mit verändertem Leitkoeffizienten","formula":"f(x,a) = a·x²","x":[-3,3],"y":[-2,2],"labels":["x","Koeffizient a"],"start":[2,1],"question":"Wann öffnet sich die Parabel nach unten?","answers":["Wenn a<0.","Wenn x<0."],"correct":0,"feedback":"Ein negativer Leitkoeffizient kehrt die Öffnungsrichtung um. Bei a=0 ist der gezeigte Grenzfall konstant.",f:(x,a)=>a*x*x},
 sector:{"name":"Fläche eines Kreissektors","formula":"A(r,θ) = πr²·θ/360°","x":[0,3],"y":[0,360],"labels":["Radius r","Winkel θ (°)"],"start":[1,180],"question":"Wie ändert sich die Fläche bei doppeltem Radius und gleichem Winkel?","answers":["Sie vervierfacht sich.","Sie verdoppelt sich."],"correct":0,"feedback":"Der Winkelanteil bleibt konstant; der Radius steht im Quadrat.",f:(r,t)=>Math.PI*r*r*t/360},
 sqrt:{"name":"Quadratwurzel aus einer Summe","formula":"f(x,y) = √(x+y), x,y ≥ 0","x":[0,8],"y":[0,8],"labels":["x","y"],"start":[2,2],"question":"Welche Höhe misst du, wenn x+y=9?","answers":["3.","9."],"correct":0,"feedback":"Die nichtnegative Quadratwurzel ist die Zahl, deren Quadrat den Radikanden ergibt.",f:(x,y)=>Math.sqrt(x+y)},
 square:{name:'Quadratische Funktion (allgemeines Beispiel)',formula:'f(x, y) = x² + y²',x:[-3,3],y:[-3,3],labels:['x','y'],start:[1,2],question:'Was ist der kleinste Wert der Funktion?',answers:['0 bei x=y=0.','−1 bei x=y=−1.'],correct:0,feedback:'Quadrate sind nichtnegativ. Die Schüssel illustriert ein Minimum; sie ist kein Beweis des ausgewählten Themas.',f:(x,y)=>x*x+y*y}
};
export function demoKind(topic:string):Kind{
 const t=topic.trim().toLowerCase().normalize('NFC');
 if(/(^|\b)(summe|addition|addieren)(\b|$)/.test(t))return 'sum';
 if(/gaussianmonomial|gaussian monomial|gaußsche glocke|gauß-funktion|normalverteilung/.test(t))return 'gaussian';
 if(/zeta|riemannsche vermutung|riemannhypothesis/.test(t))return 'zeta';
 if(/haslargesplit|depthbounds|monoton|untergrenze|schranke/.test(t))return 'threshold';
 if(/^(?:subtraktion|differenz)(?:\s*\(mathematik\))?$/.test(t))return 'difference';
 if(/^(?:multiplikation|produkt)(?:\s*\(mathematik\))?$/.test(t))return 'product';
 if(/^(?:betrag|absolutbetrag|abstand)(?:\s*\(mathematik\))?$/.test(t))return 'absolute';
 if(/^(?:sinus|sinus und kosinus|sinusfunktion)(?:\s*\(mathematik\))?$/.test(t))return 'sine';
 if(/^(?:exponentialfunktion|exponentielles wachstum)(?:\s*\(mathematik\))?$/.test(t))return 'exponential';
 if(/^(?:ableitung|differentialrechnung|differenzenquotient)(?:\s*\(mathematik\))?$/.test(t))return 'derivative';
 if(/^(?:integral|integralrechnung|bestimmtes integral)(?:\s*\(mathematik\))?$/.test(t))return 'integral';
 if(/^(?:komplexe zahl|komplexe zahlen|komplexe ebene)(?:\s*\(mathematik\))?$/.test(t))return 'complex';
 if(/^(?:division|quotient|bruchrechnung)(?:\s*\(mathematik\))?$/.test(t))return 'ratio';
 if(/^(?:potenz|potenzieren|potenzfunktion)(?:\s*\(mathematik\))?$/.test(t))return 'power';
 if(t==="logarithmus")return 'logarithm';
 if(t==="determinante")return 'determinant';
 if(t==="skalarprodukt")return 'dot';
 if(t==="euklidische norm")return 'norm';
 if(t==="euklidischer abstand")return 'norm';
 if(t==="satz des pythagoras")return 'pythagoras';
 if(t==="varianz (stochastik)")return 'variance';
 if(t==="wahrscheinlichkeit")return 'probability';
 if(t==="bedingte wahrscheinlichkeit")return 'conditional';
 if(t==="lineare funktion")return 'linear';
 if(t==="quadratische funktion")return 'quadratic';
 if(t==="kreis")return 'sector';
 if(t==="wurzel (mathematik)")return 'sqrt';
 return 'square'
}

export type LabSource={title:string,revision:string,url:string,heading:string,via:string};
export type LabTopic=string|LabSource;
export function isDiscrete(kind:Kind){return kind==='gaussian'||kind==='power'}
export type Experiment={label:string,from:[number,number],to:[number,number],observe:string};
export const experiments:Record<Kind,Experiment>={
 sum:{label:'x + 1 ausprobieren',from:[1,2],to:[2,2],observe:'Eine Einheit mehr in x ergibt eine Einheit mehr Höhe.'},
 gaussian:{label:'j wechseln bei x=0',from:[0,0],to:[0,1],observe:'Die Glocke liefert 1, das Monom für j=1 liefert 0.'},
 zeta:{label:'Nullstelle 1 ↗',from:[.5,14],to:[.5,zeros[0]],observe:'Der Betrag nähert sich null; ein numerischer Befund, kein Beweis.'},
 threshold:{label:'Anforderung erhöhen',from:[8,5],to:[8,9],observe:'Die Garantie reicht bei 9 nicht mehr aus; die Höhe wird negativ.'},
 logarithm:{"label":"Basis verdoppeln","from":[4,2],"to":[4,4],"observe":"4 = 2² = 4¹; deshalb sinkt die Höhe von 2 auf 1."},
 determinant:{"label":"Singulären Fall finden","from":[2,2],"to":[1,1],"observe":"Bei x=y=1 sind beide Zeilen gleich; die Determinante fällt auf 0."},
 dot:{"label":"Orthogonalität messen","from":[2,1],"to":[2,-0.5],"observe":"2·(−0,5)+1=0: Die gewählten Vektoren sind orthogonal."},
 norm:{"label":"Vektor skalieren","from":[1,1],"to":[2,2],"observe":"Die Distanz wächst von √2 auf 2√2."},
 pythagoras:{"label":"Eine Kathete verlängern","from":[3,4],"to":[6,4],"observe":"Nur die erste Kathete wird verdoppelt. Die Hypotenuse wächst nicht auf das Doppelte."},
 variance:{"label":"Streuung aufheben","from":[0,4],"to":[2,2],"observe":"Der Mittelwert bleibt 2, aber die Varianz sinkt von 4 auf 0."},
 probability:{"label":"Ein Ereignis wahrscheinlicher machen","from":[0.5,0.4],"to":[0.8,0.4],"observe":"Nur P(A) steigt von 0,5 auf 0,8; P(A∩B) steigt von 0,2 auf 0,32."},
 conditional:{"label":"Bedingung erweitern","from":[0.2,0.5],"to":[0.2,0.8],"observe":"Bei gleicher Schnittmenge sinkt der bedingte Anteil von 0,4 auf 0,25."},
 linear:{"label":"Steigung verdoppeln","from":[2,1],"to":[2,2],"observe":"Bei x=2 steigt der Funktionswert von 3 auf 5, weil der Achsenabschnitt konstant ist."},
 quadratic:{"label":"Parabel nach unten öffnen","from":[2,1],"to":[2,-1],"observe":"Der Wert bei x=2 wechselt von 4 auf −4."},
 sector:{"label":"Radius verdoppeln","from":[1,180],"to":[2,180],"observe":"Der Halbkreis wächst von π/2 auf 2π, also auf das Vierfache."},
 sqrt:{"label":"Radikanden vervierfachen","from":[2,2],"to":[8,8],"observe":"Die Summe wächst von 4 auf 16; die Wurzel verdoppelt sich von 2 auf 4."},
 square:{label:'Zum Ursprung bewegen',from:[1,2],to:[0,0],observe:'Beide Quadrate verschwinden, der Wert ist 0.'},
difference:{label:"Beide Zahlen +1",from:[1, 0],to:[2, 1],observe:"Die Differenz bleibt 1."},
product:{label:"Vorzeichen wechseln",from:[2, 1],to:[-2, 1],observe:"Ein negatives Vorzeichen spiegelt die Höhe unter die Nullebene."},
absolute:{label:"x und y vertauschen",from:[2, -1],to:[-1, 2],observe:"Die Höhe bleibt 3 trotz Vertauschung."},
sine:{label:"Phase π/2 ausprobieren",from:[0, 0],to:[0, 1.5707963267948966],observe:"Die Höhe ändert sich von 0 auf 1."},
exponential:{label:"Basis unter 1",from:[1, 2],to:[1, 0.5],observe:"Mit Basis 1/2 fällt die Kurve statt zu wachsen."},
derivative:{label:"Schritt h gegen 0",from:[1, 1],to:[1, 0],observe:"Die Höhe 3 nähert sich der Tangentensteigung 2."},
integral:{label:"Grenzen vertauschen",from:[0, 2],to:[2, 0],observe:"Die orientierte Fläche wechselt von 2 zu −2."},
complex:{label:"An reeller Achse spiegeln",from:[1, 2],to:[1, -2],observe:"Der Betrag √5 bleibt gleich."},
ratio:{label:"Nenner verdoppeln",from:[4, 1],to:[4, 2],observe:"Die Höhe halbiert sich von 4 auf 2."},
power:{label:"Von n=2 zu n=3",from:[-1.5, 2],to:[-1.5, 3],observe:"Bei negativem x ändert sich das Vorzeichen."},
};

export type Prediction={question:string,choices:string[],correct:number,delta:number,before:number,after:number};
export function predictionFor(kind:Kind,level:number):Prediction{
 const e=experiments[kind],d=demos[kind],before=d.f(...e.from),after=d.f(...e.to),delta=after-before;
 const precision=kind==='zeta'?5:3;
 const fmt=(v:number)=>Number(v.toFixed(precision)).toString().replace('.',',');
 const change=Number(delta.toFixed(precision));
 if(level<2){
  const choices=['Steigt','Sinkt','Bleibt gleich'];
  return {question:'Wie verändert sich die Höhe?',choices,correct:change>0?0:change<0?1:2,delta,before,after}
 }
 const gap=Math.max(1,Math.abs(change)*.5);
 const values=[change-gap,change,change+gap];
 const shift=Array.from(kind).reduce((a,c)=>a+c.charCodeAt(0),0)%3;
 const choices=values.slice(shift).concat(values.slice(0,shift)).map(fmt);
 return {question:'Wie groß ist die Änderung Δ = Nachher − Vorher?',choices,correct:choices.indexOf(fmt(change)),delta,before,after}
}
