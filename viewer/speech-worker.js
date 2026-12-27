// Offline German speech fallback. meSpeak 2.0.2 (GNU GPL), Norbert Landsteiner, based on eSpeak.
const me = require('mespeak');
if (!me.isConfigLoaded()) me.loadConfig(require('mespeak/src/mespeak_config.json'));
me.loadVoice(require('mespeak/voices/de.json'));
self.onmessage = ({data}) => {
  const wav=me.speak(data,{voice:'de',speed:152,rawdata:'array'});
  if(!wav?.length) throw Error('Empty audio');
  const bytes=new Uint8Array(wav);
  self.postMessage(bytes.buffer,[bytes.buffer]);
};
