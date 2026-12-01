const form = document.querySelector('#chatForm');
const input = document.querySelector('#message');
const messages = document.querySelector('#messages');
const mic = document.querySelector('#mic');
const avatar = document.querySelector('#avatar');
const statusText = document.querySelector('#status');
const speakToggle = document.querySelector('#speakToggle');
const voiceSelect = document.querySelector('#voiceSelect');
const voiceHelp = document.querySelector('#voiceHelp');
const sources = document.querySelector('#sources');
const voicePreferenceKey = 'avatarVoiceURI';

function refreshVoiceOptions() {
  if (!voiceSelect || !('speechSynthesis' in window)) return;
  const voices = speechSynthesis.getVoices()
    .filter(voice => voice.lang.toLowerCase().startsWith('pt'))
    .sort((a, b) => Number(b.lang.toLowerCase() === 'pt-br') - Number(a.lang.toLowerCase() === 'pt-br') || a.name.localeCompare(b.name));
  const savedVoiceURI = localStorage.getItem(voicePreferenceKey);
  voiceSelect.replaceChildren();

  const automaticOption = document.createElement('option');
  automaticOption.value = '';
  automaticOption.textContent = 'Automática (português do Brasil)';
  voiceSelect.appendChild(automaticOption);

  voices.forEach(voice => {
    const option = document.createElement('option');
    option.value = voice.voiceURI;
    option.textContent = `${voice.name} — ${voice.lang}`;
    voiceSelect.appendChild(option);
  });

  voiceSelect.value = voices.some(voice => voice.voiceURI === savedVoiceURI) ? savedVoiceURI : '';
  voiceHelp.textContent = voices.length
    ? 'A escolha será usada nas próximas respostas.'
    : 'Nenhuma voz em português foi listada pelo navegador.';
}

if (voiceSelect) {
  if ('speechSynthesis' in window) {
    refreshVoiceOptions();
    speechSynthesis.onvoiceschanged = refreshVoiceOptions;
  } else {
    voiceSelect.disabled = true;
    voiceHelp.textContent = 'A escolha de voz não está disponível neste navegador.';
  }
  voiceSelect.addEventListener('change', () => {
    if (voiceSelect.value) localStorage.setItem(voicePreferenceKey, voiceSelect.value);
    else localStorage.removeItem(voicePreferenceKey);
  });
}

function addMessage(text, role) {
  const div = document.createElement('div'); div.className = `message ${role}`; div.textContent = text; messages.appendChild(div); messages.scrollTop = messages.scrollHeight;
}
function setState(state, label) { avatar.className = `avatar ${state}`; statusText.textContent = label; }
function speak(text) {
  if (!speakToggle.checked || !('speechSynthesis' in window)) return;
  speechSynthesis.cancel(); const utter = new SpeechSynthesisUtterance(text); utter.lang = 'pt-BR'; utter.rate = 1;
  const selectedVoice = speechSynthesis.getVoices().find(voice => voice.voiceURI === voiceSelect?.value);
  if (selectedVoice) { utter.voice = selectedVoice; utter.lang = selectedVoice.lang; }
  utter.onstart = () => setState('speaking', 'Respondendo...'); utter.onend = () => setState('idle', 'Pronto para ajudar'); speechSynthesis.speak(utter);
}
async function sendMessage(text) {
  addMessage(text, 'user'); input.value = ''; setState('thinking', 'Consultando a base da escola...');
  try {
    const res = await fetch('/api/chat', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({message:text})});
    if (!res.ok) throw new Error('Falha na solicitação'); const data = await res.json(); addMessage(data.answer, 'assistant');
    sources.textContent = data.sources.length ? `Fontes consultadas: ${data.sources.join(', ')}` : 'Nenhuma fonte escolar localizada.'; speak(data.answer);
    if (!speakToggle.checked) setState('idle', 'Pronto para ajudar');
  } catch (e) { addMessage('Não foi possível enviar sua pergunta. Verifique a conexão e tente novamente.', 'assistant'); setState('idle', 'Ocorreu um erro'); }
}
form.addEventListener('submit', e => { e.preventDefault(); const text = input.value.trim(); if (text) sendMessage(text); });

const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;
if (Recognition) {
  const recognition = new Recognition(); recognition.lang='pt-BR'; recognition.interimResults=true; recognition.continuous=false;
  mic.addEventListener('click', () => { speechSynthesis.cancel(); recognition.start(); });
  recognition.onstart = () => { mic.classList.add('active'); setState('listening', 'Estou ouvindo...'); };
  recognition.onresult = e => { let finalText=''; for (let i=e.resultIndex;i<e.results.length;i++) { input.value=e.results[i][0].transcript; if(e.results[i].isFinal) finalText += e.results[i][0].transcript; } if(finalText) sendMessage(finalText); };
  recognition.onend = () => { mic.classList.remove('active'); if(!avatar.classList.contains('thinking')) setState('idle','Pronto para ajudar'); };
  recognition.onerror = () => { mic.classList.remove('active'); setState('idle','Não consegui ouvir. Tente novamente.'); };
} else { mic.disabled=true; mic.title='Reconhecimento de voz não suportado neste navegador'; }
