"""Small offline mathematical lexicon. No dependence on source paths or benchmark data."""

from __future__ import annotations

import re
import unicodedata
from collections import Counter
from functools import lru_cache

# Canonical concept | extra identifier components | multilingual aliases.
# A concept matches its own snake_case / spaced / camelCase spelling too.
# A leading ? denotes an ambiguous term that needs another mathematical signal.
_LEXICON = """
[math/number_theory/analytic_number_theory]
zeta|riemann|ζ;zetafunktion;zetafunktions;zetafunktionen;fonction zêta;función zeta
riemann_hypothesis|zeta|riemannsche vermutung;riemannschen vermutung;hypothèse de riemann;hipótesis de riemann
l_function|lfunction|l functions;l funktionen;fonction l;fonctions l;función l;funciones l;lfunction
dirichlet|character|dirichletsche;dirichletschen;dirichletsch
euler_product|prod|eulerprodukt;produit eulérien;produit d euler;producto de euler
prime_number_theorem|primes|primzahlsatz;primzahlsatzes;théorème des nombres premiers;teorema de los números primos
prime_distribution|primes|primzahlverteilung;verteilung der primzahlen;distribution of primes;\
répartition des nombres premiers;distribución de los números primos
critical_line|real|kritische gerade;kritischen geraden;kritische linie;kritischen linie;droite critique;\
ligne critique;recta crítica;línea crítica
critical_strip|strip|kritischer streifen;kritischen streifen;bande critique;franja crítica
zero_free|nonvanishing nonzero|zero free region;nullstellenfrei;nullstellenfreie;nullstellenfreiheit;sans zéro;\
sin ceros
[math/number_theory]
natural_number|nat|natural numbers;natürliche zahlen;nombres naturels;números naturales;ℕ
integer|int|integers;ganze zahlen;nombres entiers;números enteros;ℤ
rational_number|rat|rational numbers;rationale zahlen;nombres rationnels;números racionales;ℚ
prime|primes|primes;primzahl;primzahlen;nombres premiers;nombre premier;número primo;números primos;primos;primality
coprime|gcd|coprimality;teilerfremd;premiers entre eux;coprimos
divisibility|dvd divides|divides;divisible;teilt;teilbarkeit;divisibilité;divisibilidad
congruence|mod|congruencia;congruent;kongruenz;kongruenzen;congruencias
modulo|mod|modulus;modul;moduli;módulo
?character|characters|characters;charakter;charaktere;charakters;charakteren;caractère;caractères;carácter;caracteres
?primitive||primitiv;primitiver;primitiven;primitif;primitifs;primitivo;primitivos
?conductor||leiter;conducteur;conductores
?arithmetic|arith|arithmetik;arithmétique;aritmética
?twist|twisted|twists;twisting;verdrehung;verdrehungen;tordu;torsion cuadrática
?quadratic|quad|quadratisch;quadratische;quadratischen;quadratic;quadratique;cuadrático
residue_class|residue|residue classes;restklasse;restklassen;classe résiduelle;clase de residuos
[math/analysis/complex_analysis]
complex_number|complex|complex numbers;komplexe zahlen;komplexen zahlen;nombres complexes;números complejos;ℂ
real_part|real re|realteil;realteils;realteile;partie réelle;parte real;realpart;ℜ
imaginary_part|imaginary im|imaginärteil;partie imaginaire;parte imaginaria;ℑ
half_plane|halfplane|halfplane;half planes;halbebene;halbebenen;demi plan;semiplano
analytic_continuation|analytic|analytische fortsetzung;analytischen fortsetzung;prolongement analytique;\
continuación analítica
holomorphic|analytic differentiable|holomorph;holomorphe;holomorphe funktion;holomorfa;holomorfía
meromorphic|analytic|meromorph;méromorphe;meromorfa
functional_equation|symmetry|funktionalgleichung;funktionalgleichungen;équation fonctionnelle;ecuación funcional
gamma|gammafactor|Γ;gammafunktion;gammafaktor;gammafaktoren;facteur gamma;factor gamma
pole|poles|poles;polstelle;polstellen;pôle;pôles;polo;polos
?reflection|reflect symmetry|reflect;reflected;spiegelung;spiegelpunkt;gespiegelt;réflexion;reflejo;reflexión
?completed|completion|vervollständigte;vervollständigten;complétée;completada
?strip||streifen;bande;franja
[math/analysis]
real_number|real|real numbers;reelle zahlen;nombres réels;números reales;ℝ
nonvanishing|nonzero ne zero|non vanishing;nonzero;non zero;does not vanish;verschwindet nicht;nichtverschwindend;\
nichtverschwindung;ne s annule pas;non nul;no se anula;no nulo
?zero|zeros|zeros;zéros;nullstelle;nullstellen;nullstellenbereich;nullstellenmenge;racine;racines;ceros;cero;\
vanishes;vanishing;verschwindet;verschwinden
?nontrivial||non trivial;nichttrivial;nichttriviale;nichttrivialen;non triviaux;no triviales
?trivial||triviale;trivialen;triviaux;triviales
?limit|tendsto|grenzwert;grenzwerte;limite;límites;tendsto
convergence|convergent tendsto|converges;convergent;konvergenz;konvergiert;converge;convergencia
continuity|continuous|continuous;stetigkeit;stetig;continuité;continuidad
derivative|deriv differentiable|deriv;differentiation;ableitung;ableitungen;dérivée;derivada
integral|integrable|integration;integrale;intégrale;intégration;integración
?sum|summation|sums;summe;summen;somme;sommes;suma;sumas
?absolute_value|abs|absolutbetrag;betrag;betrags;valeur absolue;valor absoluto
?exponential|exp|exponentiell;exponentielle;exponentiellen;exponentiell;exponentielle;exponencial
?weighted|weight|gewichtet;gewichtete;gewichteten;gewichte;pondérée;ponderada
series|summable tsum|reihe;reihen;série;series;serie;tsum
logarithm|log|logarithmus;logarithme;logaritmo;logarithmic;logarithmische;logarithmischen
asymptotic|asymptotics bigo|asymptotics;asymptotik;asymptotisch;asymptotique;asintótico
?exponent|pow power|exponents;exponenten;exposant;exponente
?eventually|attop|attop;hinreichend groß;hinreichend große;à partir d un certain rang;suficientemente grande
?norm|normsq|norms;normen;norme;norma
[math/analysis/measure_theory]
measure_theory|measure|maßtheorie;théorie de la mesure;teoría de la medida
measurable|measure|messbar;messbarkeit;mesurable;medible
lebesgue|integral|lebesgueintegral;lebesguemaß
[math/algebra/linear_algebra]
linear_independence|independent linearindependent|linearindependent;linear independent;linearly independent;\
linear unabhängig;lineare unabhängigkeit;linéairement indépendants;indépendance linéaire;independencia lineal;\
linealmente independientes
vector_space|module|vector spaces;vektorraum;vektorräume;espace vectoriel;espacio vectorial
matrix|matrices|matrices;matrizen;matrice;matriz
determinant|det|determinants;determinante;determinanten;déterminant
eigenvalue|eigenvector|eigenvalues;eigenwert;eigenwerte;valeur propre;valor propio
?rank|finrank|rang;rango;finrank
?dimension|finrank dim|dimensions;dimensionen;dimensión;dimensiones
?basis|span|bases;base;basen
?span|spanning|spans;aufspannen;aufgespannt;engendré;generado
?linear_form|forms|linear forms;linearform;linearformen;formes linéaires;formas lineales
[math/algebra]
polynomial|poly|polynomials;polynom;polynome;polynôme;polinomio
homomorphism|hom|homomorphismus;homomorphisme;homomorfismo
isomorphism|equiv|isomorphismus;isomorphisme;isomorfismo
?group||gruppe;gruppen;groupe;grupo
?ring||ringe;anneau;anillo
?field||körper;corps;cuerpo
?inverse|inv|inversen;inverser;inverso;inversa
[math/geometry/geometry_of_numbers]
covolume|volume|covolumes;kovolumen;covolumen
?lattice|lattices|lattices;gitter;gitters;réseau;retículo
?height|heights|höhe;höhen;hauteur;altura
[math/geometry]
euclidean||euklidisch;euklidische;euclidien;euclidiana
manifold|smooth|mannigfaltigkeit;variété;variedad
metric_space|dist|metrischer raum;espace métrique;espacio métrico
topology|topological|topologie;topologisch;topología
[math/probability]
probability||wahrscheinlichkeit;probabilité;probabilidad
random_variable|random|zufallsvariable;variable aléatoire;variable aleatoria
expectation|mean|erwartungswert;espérance;esperanza
variance||varianz;varianza
[math/inequalities]
inequality|le lt|inequalities;ungleichung;ungleichungen;inégalité;inégalités;desigualdad;desigualdades;≤;≥
upper_bound|upper le|upper bounds;obere schranke;oberen schranke;obere grenze;borne supérieure;majoration;cota superior
lower_bound|lower ge|lower bounds;untere schranke;unteren schranke;untere grenze;borne inférieure;minoration;\
cota inferior
positivity|positive pos|positiv;positivität;positivité;positividad
nonnegative|nonneg|nonnegativ;non negative;nichtnegativ;non négatif;no negativo;nonneg
?bound|bounds estimate|bounds;estimate;estimates;schranke;schranken;abschätzung;abschätzungen;borne;bornes;cota;cotas
?positive|pos|positiven;positive;positiver;positif;positivo
?remainder|error|error;errors;fehler;erreur;remainders;restterm;restglied;restabschätzung;fehlerterm;reste;residuo;resto
?cancel|cancellation|cancellation;kürzen;kürzung;aufheben;annulation;cancelación
[math/combinatorics]
binomial|choose|binomialkoeffizient;coefficient binomial;coeficiente binomial
permutation|perm|permutations;permutationen;permutaciones
cardinality|card fintype|kardinalität;mächtigkeit;cardinalité;cardinalidad
[math/logic/lean]
lean|mathlib|lean4;mathlib
?rewrite|rw|umschreiben;réécriture;reescritura
definitional_equality|rfl|definitionale gleichheit;égalité définitionnelle;igualdad definicional
proof_term|proof term|beweisterm;terme de preuve;término de prueba
simp|simplify|simp only;simp_all;simpa
linarith|linear arithmetic|nlinarith
tactic|tactics|tactics;taktik;taktiken;tactique;táctica
elaboration|elaborator|elaborierung;élaboration;elaboración
[math/logic]
axiom|axioms|axioms;axiome;axiomen;axiomes;axioma;axiomas
theorem|lemma|theorems;theoreme;théorème;théorèmes;teorema;teoremas
lemma|theorem|lemmas;lemmata;hilfssatz;hilfssätze;lemme;lemmes;lema;lemas
proof|prove|proofs;beweisführung;prove;proves;proved;beweis;beweise;beweisen;beweises;beweist;preuve;\
démonstration;prouver;prueba;demostración;demostrar
contradiction|absurd|widerspruch;widerspruchsbeweis;contradicción
induction|induct|induktion;récurrence;inducción
equivalence|iff|equivalent;äquivalente;äquivalenz;équivalence;equivalencia;↔
?hypothesis|assumption|hypotheses;hypothese;annahme;voraussetzung;voraussetzungen;hypothèse;hipótesis
?equality|eq|gleichheit;égalité;igualdad
"""

_CAMEL = re.compile(r"(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])")
_WORD = re.compile(r"[^\W_]+|[≤≥↔ℜℑℂ]")
_TRANSLATE = str.maketrans({"ℂ": " ℂ ", "ℜ": " ℜ ", "ℑ": " ℑ ", "ζ": " ζ ", "Γ": " Γ "})


def _tokens(text):
    text = _CAMEL.sub(" ", text.translate(_TRANSLATE))
    folded = unicodedata.normalize("NFD", text.casefold())
    return _WORD.findall("".join(c for c in folded if not unicodedata.combining(c)))


_ENTRIES = {}
_PHRASES = {}
for _line in _LEXICON.strip().splitlines():
    if _line.startswith("["):
        _domain = _line[1:-1]
        continue
    _key, _extra, _alternates = _line.split("|")
    _concept = _key.lstrip("?")
    _ENTRIES[_concept] = (_domain, _key.startswith("?"), tuple(_extra.lower().split()))
    for _alias in [_concept, *_alternates.split(";")]:
        _parts = tuple(_tokens(_alias))
        if _parts:
            _PHRASES.setdefault(_parts[0], {})[_parts] = _concept


# Split only fully recognized compounds. Arbitrary substrings inside identifiers
# are deliberately excluded (e.g. "ring" in "string" or "prime" in "primer").
_COMPOUNDS = {
    "zetafunktionsnullstellen": ("zeta", "zero"),
    "zetanullstellen": ("zeta", "zero"),
    "nullstellenausschluss": ("zero_free",),
    "primzahlfehler": ("prime", "remainder"),
    "primzahlfehlerterm": ("prime", "remainder"),
    "primzahlschranke": ("prime", "bound"),
    "primzahlabschatzung": ("prime", "bound"),
    "primzahlsumme": ("prime", "series"),
    "funktionsgleichung": ("functional_equation",),
    "hauptungleichung": ("inequality",),
    "positivitatsbeweis": ("positivity", "proof"),
    "axiomenliste": ("axiom",),
    "axiomliste": ("axiom",),
    "beweisschritt": ("proof",),
    "beweisschritte": ("proof",),
    "beweisidee": ("proof",),
    "nichtverschwindungsbeweis": ("nonvanishing", "proof"),
}


@lru_cache(maxsize=4096)
def _analyze(text):
    tokens = _tokens(text)
    found = {}
    if "ℂ" in text or "complex" in tokens:
        if "re" in tokens:
            found["real_part"] = None
        if "im" in tokens and ".im" in text:
            found["imaginary_part"] = None
    for i, token in enumerate(tokens):
        if token in _COMPOUNDS:
            for concept in _COMPOUNDS[token]:
                found.setdefault(concept, None)
        choices = _PHRASES.get(token)
        if not choices:
            continue
        # Prefer multiword expressions over a weaker individual term.
        for n in range(min(5, len(tokens) - i), 0, -1):
            concept = choices.get(tuple(tokens[i : i + n]))
            if concept:
                found.setdefault(concept, None)
                break
    if (
        not any(not _ENTRIES[key][1] for key in found)
        and len(found) < 2
        and not any(
            t in {"nullstelle", "nullstellen", "grenzwert", "grenzwerte", "finrank", "teilerfremd", "gitter"}
            for t in tokens
        )
    ):
        return (), (), ()
    counts = Counter()
    terms = {}
    for concept in found:
        domain, _, expansion = _ENTRIES[concept]
        while domain:
            counts[domain] += 1
            domain = domain.rpartition("/")[0]
        for word in (*concept.split("_"), *expansion):
            if len(word) >= 2:
                terms.setdefault(word, None)
    domains = sorted(counts, key=lambda x: (-x.count("/"), -counts[x], x))
    return tuple(found), tuple(domains), tuple(terms)


def analyze(text: str) -> dict[str, list[str]]:
    """Return canonical concepts, most-specific-first domains and English retrieval terms."""
    concepts, domains, terms = _analyze(text[:4096])
    return {"concepts": list(concepts), "domains": list(domains), "terms": list(terms)}
