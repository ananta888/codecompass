import type {LabTopic,LabSource} from './function-demos';
import {loginUrl} from './sso';
import {depthKey,depthLesson} from './guided-depth';
import {entryStudy} from './guided-entry';
import {Inspector} from './inspect';
import {Learning} from './learning';
import {lesson} from './activities';
import {Narrator} from './narrator';
import {Guide,Branch} from './guide';
import {Chat} from './chat';
import {HostListener,Component,ViewChild,signal,provideZonelessChangeDetection,ChangeDetectorRef,inject} from '@angular/core';
import {bootstrapApplication} from '@angular/platform-browser';
import {GraphViewerComponent} from './graph-viewer.component';
import {Atlas,normalize,Graph,Node} from './atlas';
import {Surface} from './surface';
import {FunctionLab} from './function-lab';

const start='lean:Main.lean:6::riemannZeta_eq_zero_re';
@Component({selector:'cc-map',host:{'[class.analyzing]':"mode==='analysis'",'[class.sunny]':"mode==='guide'&&sunny",'[class.guided]':"mode==='guide'",'[class.discuss]':'discuss','[class.expanded]':'maximized','[class.zetaOnly]':"mode==='zeta'",'[class.blend]':"mode==='overlay'",'[class.rotateZ]':"target==='zeta'"}, standalone:true,imports:[GraphViewerComponent,Surface,Chat,FunctionLab],template:`
<dialog #prefs class="prefs46" (close)="voice.stop()" aria-label="Lernprofil und Stimmen">
<div class="prefhead"><button (click)="settingsVoice=false" [attr.aria-pressed]="!settingsVoice">Lernprofil</button>
<button (click)="settingsVoice=true" [attr.aria-pressed]="settingsVoice">Stimmen</button>
<button (click)="prefs.close();openAISettings()">KI-Zugang</button><button (click)="prefs.close()" aria-label="Fertig">Fertig</button></div>
@if(settingsVoice){
<h2>Wer spricht?</h2>
<section style="background:#fff1c8">
<b>Fish Audio · S3 Pro Free</b>
<p>Für alle drei Figuren. Vorlesetext und Hörproben gehen über OpenRouter an Fish Audio. Nur das Gratis-Modell, keine kostenpflichtige Umschaltung.</p>
@if(voice.online()){
@if(voice.fish.shared){<button (click)="voice.disconnect()">Gemeinschaftsstimme deaktivieren</button>}
@else{<button (click)="voice.disconnect()">Fish deaktivieren und Schlüssel löschen</button>}
}@else{
@if(voice.fish.sharedAvailable){
<a [href]="loginUrl()">Mit Ananta-Konto anmelden</a> <a href="/codecompass/api/admin">Administration</a><button (click)="voice.community()">Gemeinschaftszugang nutzen</button>
<small>Gemeinschaft standardmäßig 5× gebremst und limitiert; eigene Schlüssel ohne künstliche Wartezeit. Nur Gratis-Fish.</small>}
<label>OpenRouter-Schlüssel für Sprache
<input #key48 type="password" aria-label="OpenRouter-Sprachschlüssel" autocomplete="off" spellcheck="false" style="width:100%;font-size:16px;padding:8px;margin:6px 0" placeholder="sk-or-…" (keydown.enter)="voice.connect(key48)"></label>
<button (click)="voice.connect(key48)">Fish für diesen Tab aktivieren</button>}
<small>Separat vom Chat, nur im Arbeitsspeicher. Bei Limit oder Fehler liest die gewählte Browserstimme weiter. Fehlt sie, nutzen wir die Offline-Ersatzstimme.</small>
@if(voice.pending()){<p role="status">Fish Audio lädt …</p>}
@if(voice.error()){<p role="status">{{voice.error()}}</p>}
</section>
<p>Automatisch bevorzugt lokale Stimmen mit Qualitätsangaben wie „Premium“. Bei „Online“ erhält der Sprachdienst den vorgelesenen Text.</p>
@for(name of names;track name;let i=$index){
<section><b>{{name}}</b>
<small>Fish · {{voice.fishVoices[i][0]}}</small>
@if(voice.online()){<small>Bei Ausfall</small>}
<select [attr.aria-label]="'Stimme '+name" #v [value]="voice.prefs[i].id" (change)="voice.set(i,v.value,voice.prefs[i].rate)">
<option value="">Automatisch · {{localName()}}</option>
@for(item of voice.voices();track $index){
<option [value]="voice.id(item)" [selected]="voice.prefs[i].id===voice.id(item)">{{item.localService?'Lokal':'Online'}} · {{item.name}} ({{item.lang}})</option>}
@if(voice.prefs[i].id&&voice.prefs[i].id!=='robot'&&!voice.selected(i)){<option [value]="voice.prefs[i].id">Nicht verfügbar</option>}
<option value="robot">Einfache Ersatzstimme · offline</option></select>
<div class="rate46"><label>Tempo {{voice.prefs[i].rate}}×<input type="range" min="0.7" max="1.3" step="0.05" [attr.aria-label]="'Tempo '+name" [value]="voice.prefs[i].rate" (input)="voice.set(i,v.value,+$any($event.target).value)"></label>
<button (click)="voice.say(samples[i],i)" [attr.aria-label]="'Hörprobe '+name">▷ Hörprobe</button></div></section>}
@if(voice.enabled()){<button (click)="voice.stop()">■ Stopp</button>}
}@else{
<h2>{{editPath.at(-1)||'Alle Domänen'}}</h2>
@if(hosted){<section><b>Lernprofil · Konto</b><a [href]="loginUrl()">Anmelden</a><button (click)="learn.storeRemote()">Auf Server speichern</button><button (click)="learn.loadRemote()">Vom Server laden</button><p aria-live="polite">{{learn.remoteStatus()}}</p><small>Nur Lernstufen, Fähigkeiten und Quizfortschritt; keine Schlüssel oder Chat-Inhalte.</small></section>}
<div class="scopes46">
@for(part of scopeNames();track $index;let j=$index){
<button (click)="editDepth=j" [attr.aria-pressed]="editDepth===j">{{part}}</button>}
</div>
<section><label>Erklärniveau
<select aria-label="Erklärniveau" [value]="learn.get(edit()).level??-1" (change)="changeLevel(+$any($event.target).value)">
<option value="-1">{{editDepth?'Übernehmen · '+parentLabel():'Standard · Einstieg'}}</option>
@for(label of learn.levels;track label;let j=$index){<option [value]="j" [selected]="j===learn.get(edit()).level">{{j+1}} · {{label}}</option>}
</select></label>
<p>{{learn.prompt(edit()).split(' Bereits')[0]}}</p></section>
<section><b>Das kann ich schon</b>
@for(skill of learn.abilities;track skill;let j=$index){
<label class="skill46"><input type="checkbox" [checked]="learn.resolve(edit()).skills.includes(j)" (change)="learn.toggle(edit(),j)"> {{skill}}</label>}
<button (click)="learn.patch(edit(),{skills:undefined})">{{editDepth?'Vorwissen übernehmen':'Auswahl leeren'}}</button>
<small>{{learn.get(edit()).skills?'Eigene Auswahl':editDepth?'Vom übergeordneten Bereich übernommen':'Projektstandard'}}</small></section>
<p>Lunas Kurztest · {{learn.score(edit())[0]}} von {{learn.score(edit())[1]}} Versuchen richtig auf dieser Stufe. Wiederholungen zählen. Deine Einstufung ändert sich dadurch nicht.</p>
<small>{{learn.temporary?'Speichern blockiert. Nur in dieser Sitzung verfügbar.':'Automatisch in diesem Browser gespeichert.'}} Bei externem Chat gehen Stufe und markierte Fähigkeiten an den Anbieter.</small>
}
</dialog>
<div class="switcher">
<div role="group" aria-label="Ansicht wechseln" class="tabs">
@for(tab of modes;track tab.id){
<button [attr.aria-pressed]="mode===tab.id" (click)="showMode(tab.id)">{{tab.name}}</button>
}
</div>
<button class="prefsOpen" aria-label="KI-Einstellungen" (click)="openAISettings()">⚙ KI</button>
<button class="expand" [attr.aria-label]="maximized?'Vollbild beenden':'Vollbild'" [attr.aria-pressed]="maximized" (click)="zoomView()">{{maximized?'⤢ Zurück':'⛶ Vollbild'}}</button>
@if(mode==='overlay'){
<div class="mix"><span>Drehen</span>
<button (click)="target='graph'" [attr.aria-pressed]="target==='graph'">Karte</button>
<button (click)="target='zeta'" [attr.aria-pressed]="target==='zeta'">ζ</button>
<label>ζ <input aria-label="Deckkraft Zeta" type="range" min="15" max="90" [value]="opacity" (input)="opacity=+$any($event.target).value"> {{opacity}}%</label>
<button (click)="measure=!measure" [attr.aria-pressed]="measure">Messen</button>
</div>}
@if(mode==='guide'||mode==='analysis'){
<div class="crew">
<button class="prefsOpen" aria-label="Lernprofil" (click)="settings(prefs)">L{{level()+1}}<span> · {{learn.levels[level()]}}</span></button>
<button class="prefsOpen" aria-label="Stimmen" (click)="settings(prefs,true)">♫ Stimmen</button>
@for(name of names;track name;let i=$index){
<button [disabled]="agent.busy()" [attr.aria-label]="name" [attr.aria-pressed]="pet===i" (click)="companion(i)"><img [src]="images[i]" alt=""><span>{{name}}</span></button>
}
@if(mode==='guide'){<button (click)="talk()" [attr.aria-pressed]="voice.enabled()">{{voice.enabled()?'■ Stopp':'▷ Vorlesen'}}</button>
<button (click)="sunny=!sunny">{{sunny?'Netz':'ζ Pfad'}}</button>}
@else{@if(voice.enabled()){<button (click)="voice.stop()">■ Stopp</button>}<button (click)="discuss=!discuss" class="swap40">{{discuss?'← Analyse':'Chat →'}}</button>}
</div>}
</div>
<header><strong><i>⌘</i> CodeCompass</strong><span>{{atlas.raw.source_ref}} · {{atlas.raw.nodes.length}} Knoten · {{atlas.raw.edges.length}} Kanten</span>
<button (click)="input.click()">JSON öffnen</button><input hidden type="file" #input (change)="read(input)" accept=".json">

@if(atlas.nodes.has(start)){<button (click)="go(start)">Zum Hauptsatz</button>}
<button (click)="toggleChat()" [attr.aria-pressed]="chat">Agenten-Chat</button><button (click)="info.showModal()">Hilfe</button></header>
<dialog #info><button (click)="info.close()">Schließen</button><h2>Projektkarte</h2>
<p>Ziehen dreht die Karte. Mit dem Mausrad oder zwei Fingern zoomst du. Wähle eine Domäne und dann einen Knoten. Die Pfeile zeigen die Richtung der Beziehung.</p>
<p>Die Suche oben durchläuft alle Ebenen. Die Filter darunter wirken auf den aktuellen Ausschnitt. Die Zeta-Fläche lässt sich unabhängig drehen und abtasten. Ihre Achsen haben keine räumliche Entsprechung im Codegraphen.</p>
<p>Pfad führt von der Domäne über Quellordner und Datei zum Eintrag. Die Verbindungslinien zeigen die Gruppierung. Der Chat erhält die aktuelle Auswahl.</p>
<p>Overlay legt die Ansichten optisch übereinander. Wähle die drehbare Ebene und regle die Deckkraft von ζ. Knoten sind keine Messpunkte. „Messen“ öffnet die Werte der Zeta-Fläche.</p>
<p>Die Verweise wurden statisch ermittelt. Die deutsche Erklärung ist eine KI-Lernhilfe. Weder Verweise noch Grafik ersetzen eine formale Prüfung. JSON-Dateien werden im Browser verarbeitet.</p>
<a href="https://github.com/ananta888/codecompass/tree/main/viewer" target="_blank" rel="noopener">Quellcode · AGPL-3.0-or-later · Peter Stuiber</a>
<pre>{{atlas.raw.notice}}</pre></dialog>
@if(error()){<p role="alert">{{error()}}</p>}
<nav>
<button (click)="back()" [disabled]="!history.length">← Zurück</button>
<button (click)="show('domains')">Domänen</button><select aria-label="Domäne wählen" (change)="choose($any($event.target))"><option value="">Gebiet wählen</option>
@for(d of atlas.domains.keys();track d){<option [value]="d">{{d}}</option>}</select>
<button (click)="show('files')">Dateien</button>
<button (click)="show('lessons')" [hidden]="!lessons">Alle {{lessons}} Sätze</button>
<button (click)="show('all')">Gesamtgraph</button>
<div class="lookup"><input placeholder="Projektweit suchen …" aria-label="Projektweit suchen" #query (input)="find(query.value)" (keydown.escape)="matches=[]" (keydown.enter)="matches.length&&go(matches[0].node_id)">
@if(matches.length){<div class="hits">@for(n of matches; track n.node_id){<button (click)="go(n.node_id)">{{n.attributes['name']}} · {{n.attributes['domain_id']}}</button>}</div>}</div>
<span>{{caption}}</span></nav>
<div class="layers">
@if(tour.length){<button class="sun" (click)="step(0)">Geführter Weg</button>}
@if(current[0]==='tour'){<button (click)="step(+current[1]-1)" [disabled]="current[1]==='0'">‹</button>
<b>{{+current[1]+1}} / {{tour.length}} · {{questions[+current[1]]}}</b>
<button (click)="step(+current[1]+1)" [disabled]="+current[1]===tour.length-1">Weiter ›</button>}
<label><input type="checkbox" checked (change)="toggle('references')">╌╌▶ Verweise</label>
<label><input type="checkbox" checked (change)="toggle('contains')">━━▶ Enthält</label>
<label><input type="checkbox" checked (change)="toggle('imports')">Importe</label>
<label><input type="checkbox" checked (change)="labels=!labels">Texte in 3D</label>
</div>
<main [class.hideLabels]="!labels">
@if(mode==='guide'){
<aside class="walk">
<div class="crumbs">
<button (click)="up(0)">Alle Domänen</button>
@for(item of guide.path;track item.node.node_id;let i=$index){
<span>›</span><button (click)="up(i+1)">{{item.node.attributes['name']}}</button>
}
</div>
<div class="walkTitle"><b>{{guide.level}}</b><label>Schritt <select aria-label="Schrittgröße" [value]="guide.batch" (change)="batch(+$any($event.target).value)"><option value="5">5</option><option value="10">10</option></select></label></div>
<div class="walkCount" aria-live="polite">{{guide.visible.length}} von {{guide.here.children.length}} · {{guide.path.length===1?'nach Quellordner':'in dieser Liste'}}</div>
<div class="walkList" tabindex="0" [attr.aria-label]="guide.level" (scroll)="extend($any($event.target))">
@for(row of guide.visible;track row.node.node_id;let i=$index){
<button class="walkRow" [attr.aria-pressed]="guide.leaf===row" (pointerenter)="preview(i)" (focus)="preview(i)" (click)="drill(row)">
<span>{{i+1}}</span><div>{{row.node.attributes['name']}}
<small>L{{learn.resolve(learn.scope(row.node)).level+1}} · {{row.children.length ? description(row) : (row.node.attributes['Karte']?'Lernkarte '+row.node.attributes['Karte']:row.node.node_type)}}</small></div>›</button>
}
@if(guide.visible.length<guide.here.children.length){<button class="more" (click)="more()">Weitere {{min(guide.batch,guide.here.children.length-guide.visible.length)}} anzeigen ↓</button>}
</div>
<div class="walkBottom"><button [disabled]="!guide.path.length" (click)="up(guide.path.length-1)">← Ebene</button><button (click)="discuss=true">Zum Chat →</button></div>
</aside>
}
<article>
<app-graph-viewer #viewer [rawGraphData]="mode==='guide'?guide.graph:view" [chatOpen]="mode==='analysis'||mode==='guide'||chat" (picked)="graphPick($event)">
<div class="projection" [style.--alpha]="opacity/100">
@if(mode==='analysis'&&ins.topic){
<section class="inspect">
<div class="actions40">
<button [disabled]="!ins.stack.length" (click)="ins.back()">← Zurück</button>
<button (click)="copyTopic()">{{copied()?'Kopiert':'Link kopieren'}}</button>
@if(ins.source){<a [href]="ins.source" target="_blank" rel="noopener noreferrer">Lean auf GitHub ↗</a>}
</div>
<small>{{ins.context.domainId}} · {{ins.topic.node_type}} · {{ins.context.file}}</small>
<h2>{{ins.context.label}}</h2>
<p>{{ins.context.content}}</p>
<section class="refs40" style="background:#fff1c8;border:1px solid #e8dfd6;border-radius:12px">
 <b>Verstehen statt nur Quelltext · L{{level()+1}}</b>
 @let study=entryStudy(ins.topic,level(),ins.all);
 <p>{{study.intro}}</p>
 @for(step of study.steps;track step.actor){<details><summary>{{step.actor}} · Lernschritt</summary><p>{{step.text}}</p><button (click)="voice.say(step.text,['Ananta','Infinity','Luna'].indexOf(step.actor))">▷ Anhören</button></details>}
 <details><summary>Luna · {{study.curated?'Verständnisfrage':'Fachgebietsübung'}}</summary><p>{{study.question}}</p>
 @for(ans of study.answers;track ans;let j=$index){<button (click)="answerStudy(j)">{{ans}}</button>}
 <p aria-live="polite">{{studyFeedback()}}</p></details>
 <small>{{study.note}}</small>
 <button (click)="explainAgent(0)">Ananta · Beweisschritte</button><button (click)="explainAgent(1)">Infinity · Beispiel</button><button (click)="explainAgent(3)">Luna · Prüfung</button>
 @if(atlas.nodes.has(ins.topic.node_id)){<button (click)="viewIn3d(ins.topic.node_id)">Diesen Eintrag in 3D öffnen ↗</button>}
 <button (click)="openLab(ins.context.label)">3D-Funktionslabor mit {{names[pet]}} ↗</button>
 </section>
@if(ins.topic.attributes['Lean']){<details><summary>Lean-Quelltext</summary><pre>{{ins.topic.attributes['Lean']}}</pre></details>}
<div class="tools40"><strong>CodeCompass</strong><select aria-label="Analysewerkzeug" [value]="ins.filter" (change)="ins.filter=$any($event.target).value;ins.search(ins.query)">
<option value="all">Verknüpfungen</option>
<option value="→">Ausgehend →</option>
<option value="←">Eingehend ←</option>
<option value="corpus">Lernkarten durchsuchen</option>
</select>
<input type="search" aria-label="In Analyse suchen" placeholder="Name, Datei oder Text …" [value]="ins.query" (input)="ins.search($any($event.target).value)">
</div>
<p>{{min(ins.count,ins.results.length)}} von {{ins.results.length}} · {{ins.chosen.length}}/3 im Chat</p>
@for(hit of ins.results.slice(0,ins.count);track $index){
<div class="hit40">
<button (click)="ins.open(hit.item.node_id)"><small>{{hit.relation}} · {{hit.item.attributes['file']}}</small>{{hit.item.attributes['name']}}</button>
<button (click)="viewIn3d(hit.item.node_id)" aria-label="Verweis in 3D öffnen">3D ↗</button><button [disabled]="!ins.chosen.includes(hit.item)&&ins.chosen.length>=3" (click)="ins.toggle(hit.item)" [attr.aria-pressed]="ins.chosen.includes(hit.item)">{{ins.chosen.includes(hit.item)?'✓ Beleg':'+ Beleg'}}</button>
</div>}
@if(ins.count<ins.results.length){<button (click)="ins.count+=10">Weitere anzeigen ↓</button>}
<p>Die Verweise stammen aus dem Index. Eine Verbindung allein bestätigt keinen Beweis.</p>
</section>
}
@if(mode==='guide'&&sunny){
<div class="speech" [class.quiz]="pet!==0" aria-live="polite">
<b>{{names[pet]}} · {{pet===0?guide.selected.node.attributes['name']:pet===1?'Beispiel':'Kurztest'}} {{pet?(' · '+domain()):''}}</b>
@if(voice.error()){<small role="status">{{voice.error()}}</small>}
<div>{{story()}}</div>
<button class="answer" (click)="openLab(guide.selected.node.attributes['name'])">Interaktives Funktionslabor ↗</button>
@if(pet===2&&!feedback){
@for(answer of choices();track answer){<button class="answer" (click)="solve(answer)">{{answer}}</button>}
}
@if(pet===1){<button class="answer" (click)="explore()">Nullstelle {{zero+1}} besuchen</button>}
@if(feedback){<button class="answer" (click)="feedback='';companion(0)">Mit Ananta weiter →</button>}
</div>
<span class="key35">Zahlen = Auswahl · keine Nullstellen</span>
}
@if(visited&&mode!=='analysis'){<zeta-layer id="zeta" [journey]="mode==='guide'&&sunny" [portrait]="images[pet]" [speaker]="names[pet]" [speaking]="voice.speaking()" [markers]="pins" [offset]="offset" [focus]="focus" [measuring]="!!measurement" (jump)="drill($event)" (repeat)="repeat()" [compact]="mode!== 'guide' && (mode==='overlay'||maximized)" [controls]="mode!=='guide'&&(mode==='overlay'?measure:!maximized||showValues)" (toggleControls)="showValues=!showValues"/>}
</div>
<div class="reader" [class.large]="large">
 @if(mode==='analysis'&&voice.error()){<p role="status">{{voice.error()}}</p>}
 <div class="bar">
 <strong>{{mode==='analysis'?ins.context.label:(chat && viewer.state.selectedNode()?.label) || viewer.state.selectedNode()?.domainId || 'CodeCompass'}}</strong>
 <button (click)="large=!large" [attr.aria-pressed]="large" aria-label="Schrift vergrößern">{{large?'A−':'A+'}}</button>
 @if(mode==='analysis'){<button class="toList" (click)="discuss=false">← Analyse</button>}@else if(mode==='guide'){<button class="toList" (click)="discuss=false">← Liste</button>}@else{
 <button class="talk" (click)="toggleChat()" [attr.aria-expanded]="chat">{{chat?'Chat zu':'Chat öffnen'}}</button>
 <button aria-label="Karte schließen" (click)="chat=false;viewer.state.clearSelection()">✕</button>}
 </div>
 @if(mode==='analysis'&&ins.topic){
 <div class="refs40"><strong>Aktuelles Thema</strong><br>{{ins.context.label}}
 @for(row of ins.chosen;track row.node_id;let i=$index){<button (click)="ins.toggle(row)">[{{i+1}}] {{row.attributes['name']}} ×</button>}
 <small>„Passende Belege suchen“ ergänzt lokale Treffer zur Frage. Der Chat erhält das Thema und ausgewählte Auszüge. Lange Texte werden gekürzt.</small></div>
 }@else if(viewer.state.selectedNode(); as selected){
 <h3 class="detail-title">{{selected.label}}</h3>
 @if(selected.content){<p class="explain">{{selected.content}}</p>}
 }
 @if(mode==='guide'&&guide.leaf){<button class="continue" (click)="nextLeaf()">{{guide.leaf===guide.here.children.at(-1)?'Zur Dateiliste':'Nächster Eintrag →'}}</button>}
 @if(voice.pending()){<small role="status">Fish Audio lädt …</small>}
 @if(voice.enabled()&&mode!=='guide'&&mode!=='analysis'){<button (click)="voice.stop()">■ Stopp</button>}
 @if(activeLab();as selectedLab){<cc-function-lab [topic]="selectedLab.topic" [source]="selectedLab.source" [actor]="names[pet]" [portrait]="images[pet]" [level]="level()" (tell)="voice.say($event,pet)" (measured)="labMeasurement.set($event)" (attempted)="learn.attempt(scope(),$event)" (closed)="closeLab()"/>}
 <cc-chat #agent [learning]="learn.prompt(scope())" [inspect]="mode==='analysis'" [refs]="mode==='analysis'?ins.refs:[]" (inspectTopic)="analysis($event)" (suggest)="ins.suggest($event)" (readAloud)="voice.turns($event)" (roleSelected)="syncRole($event)" (explainGraph)="openLab($event)" [simulationContext]="activeLab()?labMeasurement():''" [catalog]="catalog" [hidden]="!chat&&mode!=='guide'&&mode!=='analysis'" [node]="mode==='analysis'?ins.context:viewer.state.selectedNode()" [extra]="mode==='analysis'?ins.evidence:[]"/>
</div>
</app-graph-viewer>
@if(viewer.state.selectedNode(); as n){
<footer>
@if(current[0]==='domains'){<button (click)="show('domain',n.label)">Domäne öffnen →</button>}
@else{
<button (click)="go(n.id)">Umgebung öffnen</button>
<button (click)="show('domain',n.domainId||'')">{{n.domainId}}</button>
@if(n.file){<button (click)="show('file',n.file)">Datei öffnen</button>}
<select aria-label="Verknüpfungen" (change)="follow($any($event.target))"><option value="">Verknüpfungen ({{atlas.adjacent.get(n.id)?.length}})</option>
@for(e of atlas.adjacent.get(n.id);track $index){
@let other=e.source_id===n.id?e.target_id:e.source_id;
<option [value]="other">{{e.source_id===n.id?'→':'←'}} {{e.relation}} · {{atlas.nodes.get(other)?.attributes?.['name']}}</option>
}</select>
}
</footer>}
</article>

</main>
`})
class MapApp{
 readonly start=start;catalog=(initial as any).qwenCatalog??{};
 @ViewChild(GraphViewerComponent) viewer?:GraphViewerComponent;
 cd=inject(ChangeDetectorRef);
 atlas=new Atlas(normalize(initial,'CodeCompass'));
 view:Graph=this.atlas.overview;
 lessons=this.count();
 caption='Domänen · statische Verknüpfungen';
 labels=true;
 hidden=new Set<string>();
 questions=['Was soll gezeigt werden?', 'Welcher Satz genügt?', 'Was liefert die allgemeinere Aussage?', 'Was haben Primzahlen damit zu tun?', 'Welche Abweichung wird gemessen?'];
 tour=this.route();
 route(){
  const path=[start,'lean:Main.lean:4::riemannHypothesis','lean:New/Main.lean:174::New.grh','lean:New/Main.lean:149::eventually_primeError_le_rpow','lean:New/Endgame/PrimeError.lean:38::primeError'];
  return path.every((k,i)=>this.atlas.nodes.has(k)&&(!i||this.atlas.adjacent.get(k)?.some(e=>e.source_id===path[i-1]&&e.target_id===k&&e.relation==='references')))?path:[];
 }
 step(j:number){if(this.tour[j])this.show('tour',String(j))}
 choose(el:HTMLSelectElement){const d=el.value;el.selectedIndex=0;if(d)this.show('domain',d)}
 toggle(k:string){
  if(this.hidden.has(k))this.hidden.delete(k);else this.hidden.add(k);
  this.show(this.current[0],this.current[1],false);
 }
 large=false;
 toggleChat(){
  this.chat=!this.chat;
  if(!this.chat){document.querySelector('.gv-detail')?.scrollTo(0,0);return}
  requestAnimationFrame(()=>{
    const panel=document.querySelector<HTMLElement>('.gv-detail');
    panel?.scrollIntoView({block:'nearest'});
    const el=panel?.querySelector<HTMLElement>('cc-chat');
    if(panel&&el)panel.scrollTop+=el.getBoundingClientRect().top-panel.getBoundingClientRect().top-105;
  })
 }
 @ViewChild(Chat) agent!:Chat;
 names=['Ananta','Infinity','Luna'];images:string[]=(initial as any).trio;
 loginUrl=loginUrl;
 readonly hosted=document.querySelector('meta[name="cc-hosted"]')!==null;
 learn=new Learning(this.atlas.raw.source_ref);
 settingsVoice=false;editPath:string[]=[];editDepth=0;
 samples=['Ich bin Ananta. Gehen wir den Beweis gemeinsam durch.','Ich bin Infinity. Stell dir vor, du faltest ein Blatt genau in der Mitte.','Ich bin Luna. Wie weit ist null Komma drei von der Mitte entfernt?'];
 localName(){return this.voice.voices().find(v=>v.localService)?.name||'keine lokale Stimme'}
 scope(){
  const n=this.mode==='analysis'?this.ins.topic:this.mode==='guide'?this.guide.selected.node:this.atlas.nodes.get(this.viewer?.state.selectedNode()?.id||'');
  return n?this.learn.scope(n):[]
 }
 level(){return this.learn.resolve(this.scope()).level}
 edit(){return this.editPath.slice(0,this.editDepth)}
 scopeNames(){return ['Projekt',...this.editPath]}
 parentLabel(){return this.learn.levels[this.learn.resolve(this.edit().slice(0,-1)).level]}
 changeLevel(value:number){
  this.learn.patch(this.edit(),{level:value<0?undefined:value});
  this.feedback='';this.measurement=''
 }
 openAISettings(){this.chat=true;if(this.mode==='guide'||this.mode==='analysis')this.discuss=true;this.agent?.openSettings()}
 settings(dialog:HTMLDialogElement,sound=false){
  this.voice.stop();this.voice.refresh();this.voice.error.set('');
  this.settingsVoice=sound;this.editPath=this.scope();this.editDepth=this.editPath.length;dialog.showModal()
 }
 voice=new Narrator();pet=0;sunny=true;
 pins:Branch[]=[];offset=0;focus=0;
 guide=new Guide(this.atlas);
 ins=new Inspector(this.atlas,this.guide);
 depthKey=depthKey;depthLesson=depthLesson;entryStudy=entryStudy;
 studyResult=signal<{id:string,level:number,text:string}|null>(null);
 lab=signal<{key:string,topic:string,source?:LabSource}|null>(null);labMeasurement=signal('');
 labKey(){return this.mode+':'+(this.mode==='analysis'?this.ins.topic?.node_id:this.mode==='guide'?this.guide.selected.node.node_id:this.viewer?.state.selectedNode()?.id||'')}
 activeLab(){const l=this.lab();return l?.key===this.labKey()?l:null}
 @HostListener('window:codecompass-meet-attached') showPairLab(){this.chat=true;this.discuss=true}
 closeLab(){this.voice.stop();this.lab.set(null);this.labMeasurement.set('')}
 openLab(topic:LabTopic){this.voice.stop();this.labMeasurement.set('');this.lab.set({key:this.labKey(),topic:(typeof topic==='string'?topic:topic.title).slice(0,200),source:typeof topic==='string'?undefined:topic});this.discuss=true;this.chat=true;requestAnimationFrame(()=>document.querySelector('cc-function-lab')?.scrollIntoView({block:'start'}))}
 studyFeedback(){const r=this.studyResult();return r&&r.id===this.ins.topic?.node_id&&r.level===this.level()?r.text:''}
 answerStudy(j:number){const study=entryStudy(this.ins.topic,this.level(),this.ins.all);const ok=j===study.correct;this.learn.attempt(this.scope(),ok);this.studyResult.set({id:this.ins.topic.node_id,level:this.level(),text:(ok?'Richtig! ':'Noch einmal: ')+study.feedback})}

 viewIn3d(id:string){if(this.atlas.nodes.has(id)){this.mode='map';this.chat=true;this.discuss=false;this.go(id)}}
 explainAgent(role:number){this.discuss=true;this.chat=true;this.agent.prepareExplanation(role)}
 copied=signal(false);
 async copyTopic(){try{await navigator.clipboard.writeText(this.ins.link);this.copied.set(true);setTimeout(()=>this.copied.set(false),1600)}catch{window.prompt('Direktlink',this.ins.link)}}
 analysis(id?:string){
  const previous=this.viewer?.state.selectedNode();
  const domain=this.guide.root.children.find(x=>x.node.attributes['name']===previous?.label);
  const target=id||(this.mode==='guide'?this.guide.selected.node.node_id:this.mode==='analysis'?this.ins.topic?.node_id:
    (this.current[0]==='domains'&&domain?domain.node.node_id:previous?.id))||(this.atlas.nodes.has(start)?start:this.guide.root.node.node_id);
  this.voice.stop();this.discuss=false;this.mode='analysis';this.ins.open(target);this.studyResult.set(null);
  if(!this.agent.busy())this.companion(this.pet);
  window.scrollTo(0,0)
 }
 description(row:Branch){
  const n=row.children.length;
  return n+' '+(n===1?['Unterbereich','Datei','Eintrag']:['Unterbereiche','Dateien','Einträge'])[this.guide.path.length]+' · '+row.cards+(row.cards===1?' Lernkarte':' Lernkarten');
 }
 @ViewChild(Surface) surface?:Surface;
 feedback='';zero=0;measurement='';
 domain(){return String(this.guide.path[0]?.node.attributes['name']??'Projekt')}
 exercise(){
  const leaf=this.guide.leaf;
  if(leaf){const study=entryStudy(leaf.node,this.level());if(study.curated)return [study.steps[1].text,study.question,study.answers[study.correct],study.answers[1-study.correct],study.feedback] as [string,string,string,string,string]}
  return lesson(this.domain(),this.level())
 }
 choices(){
  const [,q,a,b]=this.exercise();
  return q.length%2?[a,b]:[b,a]
 }
 solve(answer:string){
  const task=this.exercise();
  this.learn.attempt(this.scope(),answer===task[2]);
  this.feedback=(answer===task[2]?'Richtig! ':'Die Lösung ist '+task[2]+'. ')+task[4];
  if(this.voice.enabled())this.repeat()
 }
 explore(){
  const z=this.surface;if(!z)return;
  z.move(.5,z.zeros[this.zero]);z.reset();
  this.measurement='Bei σ = 0,5 und t ≈ '+z.t.toFixed(5).replace('.',',')+' ist der Betrag fast null. Der rote Punkt zeigt die Messung.';
  this.zero=(this.zero+1)%z.zeros.length;
  if(this.voice.enabled())this.repeat()
 }
 story(){
  if(this.pet===1)return this.measurement||this.exercise()[0];
  if(this.pet===2)return this.feedback||this.exercise()[1];
  const g=this.guide,a=g.selected.node.attributes;
  if(this.level()>0&&!g.leaf)return ['','Welche Begriffe brauchst du für diesen Bereich?','Welche Annahmen führen hier zum Ergebnis?','Verfolge die Abhängigkeiten zwischen den Lemmata in der Analyse.','Prüfe Quantoren und Hypothesen am Lean-Original.'][this.level()]+' Wähle einen Eintrag in '+a['name']+'.';
  if(!g.path.length)return 'Zieh an der Fläche. Tippe auf eine Zahl oder wähle eine Domäne aus der Liste. Die gelben Punkte zeigen Nullstellen.';
  if(g.leaf){
   const text=String(a['content']||'').trim();
   const study=entryStudy(g.leaf.node,this.level());if(study.curated)return study.intro;
    if(a['Karte'])return text;
   return 'Hier siehst du '+(g.leaf.node.node_type==='def'?'eine Definition':'einen Quelltexteintrag')+' aus '+a['file']+'. Schau dir den Originaltext an. Eine einfache Lernkarte fehlt hier noch.'
  }
  const n=g.here.children.length;
  const intro:Record<string,string>={
    Analysis:'Wie verändert sich eine Funktion, wenn du ihre Eingabe änderst? Die Zeta-Fläche zeigt dir ein Beispiel.',
    Arithmetik:'Primzahlen haben genau zwei positive Teiler. Welche Rolle spielen sie bei der Zetafunktion?',
    Algebra:'Wir suchen Rechenregeln, die für viele Zahlen und andere Objekte gelten.',
    Geometrie:'Hier geht es um Formen und Räume. Ihre Eigenschaften helfen, Zusammenhänge zu erkennen.',
    Grundlagen:'Hier findest du Begriffe, die später in den Beweisen gebraucht werden.',
    Schluss:'Hier werden frühere Ergebnisse zum Schluss des Arguments verknüpft.',
    Konstruktion:'Hier werden mathematische Objekte Schritt für Schritt aufgebaut.',
    Darstellungen:'Hier werden abstrakte Regeln durch konkrete Rechenoperationen beschrieben.',
    'Lokale Theorie':'Hier betrachten wir einzelne Stellen, etwa eine bestimmte Primzahl.'
  };
  const hint=g.path.length===1?intro[a['name']]:'';
  const ask='Tippe auf eine Zahl, um weiterzugehen.';
  return (hint||'Hier findest du '+n+' '+(n===1?(g.path.length===2?'Datei':'Eintrag'):g.level)+'.')+' '+ask
 }
 repeat(){this.voice.say(this.names[this.pet]+'. '+(this.pet?this.domain():this.guide.selected.node.attributes['name'])+'. '+this.story()+(this.pet===2&&!this.feedback?' '+this.choices().join(' oder ')+'?':''))}
 talk(){if(this.voice.enabled())this.voice.stop();else this.repeat()}
 syncRole(role:number){
  const i=[0,1,3].indexOf(role);
  if(i>=0&&['analysis','guide'].includes(this.mode))this.companion(i)
 }
 companion(i:number){
  this.voice.actor=i;this.pet=i;this.feedback='';this.measurement='';this.voice.error.set('');
  this.sunny=true;
  document.querySelector('.speech')?.scrollTo(0,0);
  const role=[0,1,3][i];
  if(this.agent.role!==role)void this.agent.change(role);
  if(this.mode==='guide'&&this.voice.enabled())this.repeat()
 }
 @HostListener('window:pagehide') quit(){this.voice.disconnect()}
 preview(i:number){
  if(i<0||i>=this.guide.visible.length)return;
  const start=Math.floor(i/this.guide.batch)*this.guide.batch;
  if(this.offset!==start||this.pins[0]!==this.guide.visible[start]||this.pins.length!==Math.min(this.guide.batch,this.guide.visible.length-start)){
   this.offset=start;this.pins=this.guide.visible.slice(start,start+this.guide.batch)
  }
  this.focus=i-start;
 }
 nextLeaf(){
  const g=this.guide,i=g.here.children.indexOf(g.leaf!)+1;
  if(i===g.here.children.length){this.up(g.path.length-1);return}
  if(i>=g.visible.length)g.more();
  this.drill(g.visible[i]);
  requestAnimationFrame(()=>document.querySelectorAll('.walkRow')[i]?.scrollIntoView({block:'nearest'}))
 }
 discuss=false;min=Math.min;
 ngAfterViewInit(){if(location.hash.startsWith('#analysis'))queueMicrotask(()=>{this.analysis(new URLSearchParams(location.hash.split('?')[1]).get('node')||undefined);this.cd.markForCheck()});else if(this.mode==='guide')queueMicrotask(()=>{this.companion(0);this.guideSync()})}
 guideSync(reset=true){
  this.preview(this.guide.leaf?this.guide.visible.indexOf(this.guide.leaf):reset?0:Math.min(this.offset,this.guide.visible.length-1));
  this.cd.detectChanges();
  const st=this.viewer?.state;
  if(st)st.selectNode(st.graph()?.nodes.find(n=>n.id===this.guide.selected.node.node_id)??null);
  if(reset)document.querySelector('.walkList')?.scrollTo(0,0);
 }
 drill(row:Branch){
  this.feedback='';this.measurement='';this.voice.error.set('');
  document.querySelector('.speech')?.scrollTo(0,0);
  this.guide.choose(row);
  this.discuss=!row.children.length;
  this.guideSync(!this.discuss);
  if(this.voice.enabled())this.repeat();
 }
 graphPick(id:string){
  if(this.mode!=='guide')return;
  const item=this.guide.visible.find(x=>x.node.node_id===id);
  if(item)this.drill(item);
  else if(this.guide.path.length)this.up(this.guide.path.length-1);
  else this.up(0);
 }
 up(depth:number){this.feedback='';this.measurement='';this.voice.error.set('');this.guide.back(depth);this.discuss=false;this.guideSync();if(this.voice.enabled())this.repeat()}
 batch(n:number){this.guide.resize(n);this.guideSync()}
 more(){const old=this.guide.visible.length;this.guide.more();this.guideSync(false);this.preview(old)}
 extend(list:HTMLElement){
  const top=list.getBoundingClientRect().top;
  const i=Array.from(list.querySelectorAll('.walkRow')).findIndex(el=>el.getBoundingClientRect().bottom>top+12);
  if(i>=0&&!this.guide.leaf)this.preview(i);
  if(list.scrollTop>0&&list.scrollTop+list.clientHeight>=list.scrollHeight-4&&this.guide.visible.length<this.guide.here.children.length)this.more()
 }
 modes=[{id:'map',name:'Karte'},{id:'guide',name:'Pfad'},{id:'zeta',name:'ζ Zeta'},{id:'overlay',name:'Overlay'},{id:'analysis',name:'Analyse'}];
 mode=location.hash==='#guide'?'guide':location.hash==='#zeta'?'zeta':location.hash==='#overlay'?'overlay':'map';
 visited=this.mode==='guide'||this.mode==='overlay'||this.mode==='zeta';target='graph';opacity=62;measure=false;showValues=false;
 maximized=false;
 showMode(id:string){
  if(id==='analysis'){this.analysis();return}
  if(this.mode==='analysis'){this.discuss=false;this.voice.stop()}
  if(this.mode==='guide'&&id!=='guide')this.voice.stop();
  this.mode=id;
  if(id==='overlay'||id==='zeta')this.visited=true;
  if(id==='guide'){this.visited=true;this.discuss=false;if(!this.agent.busy())this.companion(this.pet);this.guideSync(false)}
  this.viewer?.setViewMode('3d');
  if(id==='overlay')this.target='graph';
  try{window.history.replaceState(null,'',location.pathname+location.search+(id==='map'?'':'#'+id))}catch{}
  window.scrollTo(0,0);
 }
 @HostListener('window:hashchange') readMode(){if(location.hash.startsWith('#analysis')){this.analysis(new URLSearchParams(location.hash.split('?')[1]).get('node')||undefined);return}this.showMode(['#overlay','#zeta','#guide'].includes(location.hash)?location.hash.slice(1):'map')}
 @HostListener('document:fullscreenchange') syncFull(){this.maximized=!!document.fullscreenElement;this.cd.markForCheck()}
 @HostListener('document:keydown.escape') escape(){if(!document.fullscreenElement)this.maximized=false}
 async zoomView(){
  this.maximized=!this.maximized;
  if(this.maximized){
   this.viewer?.setViewMode('3d');
   try{await document.documentElement.requestFullscreen()}catch{/* CSS keeps the viewport filled. */}
  }else if(document.fullscreenElement)await document.exitFullscreen().catch(()=>{});
 }
 chat=false;error=signal('');matches:Node[]=[];
 history:string[][]=[];current=['domains',''];
 count(){return this.atlas.raw.nodes.filter(n=>n.attributes['Karte']).length}
 find(q:string){
  const k=q.trim().toLowerCase();
  this.matches=k?this.atlas.raw.nodes.filter(n=>[n.attributes['name'],n.attributes['content'],n.attributes['file']].some(s=>s.toLowerCase().includes(k))||String(n.attributes['Karte'])===k).slice(0,30):[];
  this.error.set(k&&!this.matches.length?'Keine Treffer':'');
 }
 follow(el:HTMLSelectElement){const id=el.value;el.selectedIndex=0;if(id)this.go(id)}
 go(id:string){this.show('near',id)}
 back(){const last=this.history.pop();if(last)this.show(last[0],last[1],false)}
 show(mode:string,id='',save=true){
  this.matches=[];this.error.set('');
  const a=this.atlas,all=a.raw.nodes;
  const graph=mode==='tour'?a.subset(this.tour.map(k=>a.nodes.get(k)!)):mode==='domains'?(this.hidden.size?new Atlas({...a.raw,edges:a.raw.edges.filter(e=>!this.hidden.has(e.relation))}).overview:a.overview):mode==='all'?a.raw:mode==='near'?a.around(id):
    a.subset(all.filter(n=>mode==='files'?/(^|_)file$/.test(n.node_type)||n.node_id.startsWith('file:'):
    mode==='file'?n.attributes['file']===id:mode==='domain'?n.attributes['domain_id']===id:n.attributes['Karte']));
  if(!graph.nodes.length){this.error.set('Für diese Ebene gibt es keine Knoten.');return}
  if(save)this.history.push(this.current);
  this.current=[mode,id];
  this.caption=mode==='near'?a.nodes.get(id)!.attributes['name']:id||({domains:'Domänen',files:'Dateien',lessons:'Lernkarten',all:'Gesamtgraph'} as Record<string,string>)[mode];
  this.view={...graph,edges:graph.edges.filter(e=>!this.hidden.has(e.relation))};
  if(mode==='tour')this.caption='Statische Verweiskette';
  this.cd.detectChanges();
  const st=this.viewer?.state;
  if((mode==='near'||mode==='tour')&&st)st.selectNode(st.graph()?.nodes.find(n=>n.id===(mode==='tour'?this.tour[+id]:id))??null);
 }
 async read(input:HTMLInputElement){
  const f=input.files?.[0];if(!f)return;
  try{
   const next=new Atlas(normalize(JSON.parse(await f.text()),f.name));
   this.atlas=next;this.guide=new Guide(next);this.ins=new Inspector(next,this.guide);this.tour=this.route();this.history=[];this.lessons=this.count();this.show(next.domains.size===1?'all':'domains','',false);
  }catch(e){this.error.set('Import fehlgeschlagen. '+String(e))}
  finally{input.value=''}
 }
}
let initial:unknown;
async function run(){
 const bytes=Uint8Array.from(atob(document.getElementById('payload')!.textContent!),c=>c.charCodeAt(0));
 initial=await new Response(new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'))).json();
 await bootstrapApplication(MapApp,{providers:[provideZonelessChangeDetection()]});
}
run().catch(e=>{document.body.textContent='Start fehlgeschlagen. '+e;console.error(e)});

