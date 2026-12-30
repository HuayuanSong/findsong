const $ = id => document.getElementById(id);
const icons = {
  note:'<path d="M9 17V5l12-2v12M9 9l12-2"/><ellipse cx="6" cy="17.5" rx="3" ry="2.5"/><ellipse cx="18" cy="15.5" rx="3" ry="2.5"/>',
  mix:'<path d="M4 6h7m4 0h5M4 12h1m4 0h11M4 18h10m4 0h2"/><circle cx="13" cy="6" r="2"/><circle cx="7" cy="12" r="2"/><circle cx="16" cy="18" r="2"/>',
  sort:'<path d="M8 5h13M8 11h9M8 17h5M3 4v16m-2-3 2 3 3-3"/>',
  search:'<circle cx="10.5" cy="10.5" r="7.5"/><path d="m16 16 5 5"/>',
  down:'<path d="m6 9 6 6 6-6"/>',
  right:'<path d="M4 12h16m-6-6 6 6-6 6"/>',
  left:'<path d="M20 12H4m6-6-6 6 6 6"/>',
  help:'<circle cx="12" cy="12" r="9.5"/><path d="M9.3 9a2.7 2.7 0 1 1 4.1 2.3Q12 12 12 14m0 3v.1"/>',
  x:'<path d="M6 6l12 12M6 18 18 6"/>',
  shuffle:'<path d="M3 6h2.5c5.5 0 7.5 12 13 12H21l-3.5-3.5M21 18l-3.5 3.5M3 18h2.5c2.4 0 3.8-2 5-3.6M14 9c1.4-2 2.6-3 5-3h2l-3.5-3.5M21 6l-3.5 3.5"/>',
  reset:'<path d="M4 4v6h6M4 10a8.3 8.3 0 1 1 .8 6"/>',
  spotify:'<circle cx="12" cy="12" r="11.5" stroke="none" fill="currentColor"/><path d="M5.2 9a17.2 17.2 0 0 1 14 1.1M6.2 12.5c3.8-1.1 8.4-.7 12 1.2M7 15.8a13 13 0 0 1 10 1.1" stroke="var(--paper)" stroke-width="1.7"/>',
  github:'<path stroke="none" fill="currentColor" d="M12 .7a11.5 11.5 0 0 0-3.6 22.4c.6.1.8-.2.8-.6v-2.2c-3.2.7-3.9-1.3-3.9-1.3-.5-1.4-1.3-1.7-1.3-1.7-1-.7.1-.7.1-.7 1.1.1 1.7 1.2 1.7 1.2 1 1.7 2.6 1.2 3.4.9.1-.7.4-1.2.7-1.5-2.6-.3-5.3-1.3-5.3-5.7 0-1.2.5-2.3 1.2-3.1-.1-.3-.5-1.5.1-3.1 0 0 1-.3 3.2 1.2a11 11 0 0 1 5.8 0c2.2-1.5 3.2-1.2 3.2-1.2.6 1.6.2 2.8.1 3.1.8.8 1.2 1.9 1.2 3.1 0 4.4-2.7 5.4-5.3 5.7.5.4.8 1.1.8 2.2v3.1c0 .4.2.7.8.6A11.5 11.5 0 0 0 12 .7Z"/>'
};
const icon = name => '<svg viewBox="0 0 24 24" aria-hidden="true">'+icons[name]+'</svg>';
document.querySelectorAll('[data-icon]').forEach(i => i.innerHTML=icon(i.dataset.icon));
const labels = {
  energy:['Energy','How intense or active the recording sounds.'],
  danceability:['Danceability','How well the tempo and rhythm suit dancing.'],
  valence:['Positivity','How cheerful the music sounds, also known as valence.'],
  acousticness:['Acousticness','How likely the track is to be acoustic.'],
  instrumentalness:['Instrumentalness','How likely the track is to have no vocals.'],
  liveness:['Liveness','How likely the recording is to include a live audience.'],
  speechiness:['Speechiness','How much spoken word the track contains.'],
  tempo:['Tempo','The estimated speed in beats per minute (BPM).']
};
const settings = {energy:0.5,danceability:0.5,valence:0.45,acousticness:0.5,instrumentalness:0.5,tempo:125.01};
const profileKeys = Object.keys(labels).filter(key => key!=='tempo');
const escapeText = text => String(text ?? '').replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;');
const time = ms => Math.floor(ms/60000)+':'+String(Math.floor(ms/1000)%60).padStart(2,'0');
const bpm = track => track.features.tempo ? Math.round(track.features.tempo)+' BPM' : '—';
const pct = n => (n*100).toFixed(n>0 && n<.01 ? 2 : 0)+'%';
const spotifyLink = (track, full=false) => {
  const title='Open '+escapeText(track.name)+' on Spotify';
  return '<a class="spotify" aria-label="'+title+'" title="'+title+'" href="https://open.spotify.com/track/'+encodeURIComponent(track.id)+'" target="_blank" rel="noopener">'+icon('spotify')+(full?'Open in Spotify':'')+'</a>';
};
let config, current, page, lastFilters, timer, pending, sequence = 0;

// Streamlit v1 component messages. Keep the iframe mounted across Python runs.
function send(type, data={}) {
  window.parent.postMessage({isStreamlitMessage:true,type:'streamlit:'+type,...data},'*');
}
function request(kind,params={}) {
  clearTimeout(timer);
  pending={kind,...params,seq:++sequence};
  if(kind==='search') {
    showSuggestions('Searching…');
  } else {
    $('status').textContent=kind==='genre'?'Finding matches…':'Finding similar songs…';
  }
  send('setComponentValue',{dataType:'json',value:pending});
}
function accept(args) {
  if(pending && args.seq!==pending.seq)return;
  const event=pending || {};
  pending=null;
  $('status').textContent='';
  const data=args.result;
  if(data.error) {
    if(args.kind==='search')showSuggestions(data.error);
    else $('status').textContent=data.error;
    return;
  }
  if(args.kind==='search') {
    if(!$('suggestions').hidden && event.query===$('query').value.trim())showChoices(data.results,event);
  } else if(args.kind==='genre') {
    page=data;
    lastFilters=event;
    renderGenre();
    if(event.scroll)$('genre-heading').focus();
  } else {
    current=data;
    $('matches').hidden=false;
    renderSong();
    if(event.kind) {
      switchMode(false);
      $('selected').querySelector('h1').focus({preventScroll:true});
      $('viewport').scrollTop=0;
    }
  }
}

function showSuggestions(message) {
  $('suggestions').hidden=false;
  $('choices').replaceChildren();
  $('feedback').textContent=message;
}
function closeSearch() {
  clearTimeout(timer);
  $('suggestions').hidden=true;
}
function find() {
  const query=$('query').value.trim();
  if(!query)return $('query').focus();
  request('search',{query,source:$('source').value});
}
function showChoices(tracks, event) {
  const inCatalog=event.source==='catalog';
  showSuggestions(tracks.length?'Choose a song':inCatalog?'No results in the '+config.first+'–'+config.last+' catalog. Try a different title or artist.':'No Spotify results. Try a different title or artist.');
  for(const t of tracks) {
    const btn=document.createElement('button');
    const details=[t.artist,t.album,t.year].filter(Boolean).map(escapeText).join(' · ');
    btn.innerHTML='<span class="name"><b>'+escapeText(t.name)+'</b><small>'+details+'</small></span><span class="hint">'+(inCatalog?time(t.duration):t.features?'Can match':'Outside catalog')+'</span>';
    btn.prepend(sleeve(t));
    btn.onclick=()=>{
      closeSearch();
      $('query').value='';
      request('song',{id:t.id,query:event.query,source:event.source});
    };
    $('choices').append(btn);
  }
}
$('lookup').onsubmit=e=>{e.preventDefault();find()};
$('dismiss').onclick=()=>{closeSearch();$('query').focus()};
$('query').oninput=()=>{
  closeSearch();
  if($('query').value.trim() && $('source').value==='catalog')timer=setTimeout(find,200);
};
$('source').onchange=()=>{
  closeSearch();updatePlaceholder();
  if($('query').value.trim())find();
};
function updatePlaceholder(){
  if(innerWidth<540) $('query').placeholder='Song or artist';
  else $('query').placeholder=$('source').value==='spotify'?'Search Spotify by song or artist':'Search '+config.count.toLocaleString('en-US')+' songs by title or artist';
}
window.addEventListener('resize',()=>{if(config)updatePlaceholder()});
document.addEventListener('pointerdown', e=>{if(!e.target.closest('.controls'))closeSearch()});
document.addEventListener('keydown', e=>{
  if($('suggestions').hidden)return;
  if(e.key==='Escape')$('dismiss').click();
  if(e.key==='ArrowDown' || e.key==='ArrowUp'){
    const options=[$('query'),...$('choices').children];
    const pos=options.indexOf(document.activeElement);
    if(pos<0)return;
    e.preventDefault();
    options[(pos+(e.key==='ArrowDown'?1:-1)+options.length)%options.length].focus();
  }
});
$('shuffle').onclick=()=>{closeSearch();$('query').value='';request('shuffle',{id:current?.seed.id})};

function chart(values,compare) {
  return profileKeys.filter(k=>!compare || k in compare).map(k=>{
    const value=pct(values[k]);
    const mark=compare?'<span class="marker" style="left:'+pct(compare[k])+'"></span>':'';
    return '<div class="bar" title="'+labels[k][1]+'"><span>'+labels[k][0]+'</span><div class="meter"><div style="width:'+value+'"></div>'+mark+'</div><span>'+value+(compare?' / '+pct(compare[k]):'')+'</span></div>';
  }).join('');
}
function renderSong() {
  const t=current.seed;
  const meta=[t.year,t.duration&&time(t.duration),t.features&&bpm(t)].filter(Boolean);
  $('selected').innerHTML=`
    <div class="record" aria-hidden="true"><div class="vinyl"></div></div>
    <div class="title"><h1 tabindex="-1">${escapeText(t.name)}</h1>${spotifyLink(t)}</div>
    <p class="artist">${escapeText(t.artist)}</p>
    <div class="meta">${meta.map(escapeText).join('<span>·</span>')}</div>
    ${t.match==='edition'?'<p class="note">Audio profile from another release with the same title, artist and matching duration.</p>':''}
    ${t.features?'<div class="profile"><h3>Sound profile <button aria-label="About audio features" id="explain">'+icon('help')+'</button></h3><button id="toggle" aria-expanded="false" aria-controls="bars">Sound profile '+icon('down')+'</button><div id="bars">'+chart(t.features)+'</div></div>':''}`;
  $('selected').querySelector('.record').append(sleeve(t));
  if(t.preview && t.preview.startsWith('https://')){
    const preview=document.createElement('audio');
    preview.preload='none';preview.controls=true;preview.src=t.preview;
    $('selected').querySelector('.meta').after(preview);
  }
  if(t.features) {
    $('explain').onclick=openGuide;
    $('toggle').onclick=()=>$('toggle').setAttribute('aria-expanded',String($('toggle').getAttribute('aria-expanded')==='false'));
  }
  $('sort').value='rank';
  $('sort').parentElement.hidden=!t.features;
  if(t.features)renderSimilar();
  else {
    $('similar').innerHTML='<p class="note">This release is outside the historical catalog, so we don’t have audio features to compare. Try a song marked “Can match” or search the catalog.</p><button class="outline">Search the catalog</button>';
    $('similar').querySelector('button').onclick=()=>{
      $('source').value='catalog';updatePlaceholder();$('query').value=t.name;$('query').focus();find();
    };
  }
}
function renderSimilar() {
  const tracks=current.tracks.slice(), key=$('sort').value;
  if(key==='year')tracks.sort((a,b)=>b.year-a.year);
  if(key==='tempo')tracks.sort((a,b)=>b.features.tempo-a.features.tempo);
  if(key==='duration')tracks.sort((a,b)=>a.duration-b.duration);
  rows($('similar'),tracks,current.seed.features);
}
$('sort').onchange=renderSimilar;

function rows(holder,tracks,reference,offset=0) {
  holder.replaceChildren();
  tracks.forEach((t,index)=>{
    const row=document.createElement('article');
    const id=holder.id+'-'+index;
    const genre=holder.id==='genre-list';
    row.innerHTML=`
      <div class="row">
        <button class="track" aria-controls="${id}" aria-expanded="false">
          <span class="rank">${String(offset+index+1).padStart(2,'0')}</span>
          <span class="name"><b>${escapeText(t.name)}</b><small>${escapeText(t.artist)}</small></span>
          <span class="tempo">${bpm(t)}</span><span class="duration">${time(t.duration)}</span>
          <span class="expand">${icon('down')}</span>
        </button>
        ${spotifyLink(t)}
      </div>
      <div class="details" id="${id}" hidden>
        <div class="legend">This song ${t.year?'('+t.year+')':''} <span>vs. ${genre?'your settings':escapeText(current.seed.name)}</span></div>
        ${chart(t.features,reference)}
        <p class="compare-tempo">Tempo <span>${t.features.tempo.toFixed(1)} / ${reference.tempo.toFixed(1)} BPM</span></p>
        <div class="actions"><button class="outline seed">${icon('note')}Find similar</button>${genre?'<button class="outline embed">Spotify player</button>':''}</div>
      </div>`;
    row.querySelector('.rank').after(sleeve(t));
    const button=row.querySelector('.track'), details=row.querySelector('.details');
    button.onclick=()=>{
      const opening=details.hidden;
      for(const open of holder.querySelectorAll('[aria-expanded="true"]')) {
        open.setAttribute('aria-expanded','false');
        const panel=$(open.getAttribute('aria-controls'));
        panel.hidden=true;
        panel.querySelector('iframe')?.remove();
        if(genre)panel.querySelector('.embed').hidden=false;
      }
      button.setAttribute('aria-expanded',String(opening));
      details.hidden=!opening;
      if(opening)row.scrollIntoView({block:'nearest'});
    };
    row.querySelector('.seed').onclick=()=>request('song',{id:t.id});
    if(genre)row.querySelector('.embed').onclick=e=>{
      const frame=document.createElement('iframe');
      frame.title='Spotify player for '+t.name;
      frame.src='https://open.spotify.com/embed/track/'+encodeURIComponent(t.id);
      frame.allow='encrypted-media';
      e.currentTarget.hidden=true;
      details.append(frame);
    };
    holder.append(row);
  });
}

function setupGenre() {
  for(const g of config.genres)$('genre').add(new Option(g,g));
  for(let year=config.first;year<=config.last;year++){
    for(const id of ['start','end'])$(id).add(new Option(year,year));
  }
  for(const [key,value] of Object.entries(settings)){
    const tempo=key==='tempo';
    const label=document.createElement('label');
    label.innerHTML=`<span>${labels[key][0]}<output for="${key}"></output></span>
      <input id="${key}" type="range" min="0" max="${tempo?245:1}" step="0.01" value="${value}" aria-label="${labels[key][0]}">
      <small>${labels[key][1]}</small>`;
    $('sliders').append(label);
    $(key).oninput=()=>{
      const n=$(key).valueAsNumber;
      label.querySelector('output').value=tempo?n+' BPM':pct(n);
      $(key).style.setProperty('--value',(100*n/$(key).max)+'%');
    };
  }
  $('start').onchange=()=>{if(Number($('start').value)>Number($('end').value))$('end').value=$('start').value};
  $('end').onchange=()=>{if(Number($('start').value)>Number($('end').value))$('start').value=$('end').value};
  resetGenre();
}
function resetGenre(){
  $('genre').value='Rock';$('start').value=1980;$('end').value=config.last;
  for(const key in settings){$(key).value=settings[key];$(key).oninput()}
}
function genreRequest(scroll=false) {
  const values=Object.fromEntries(Object.keys(settings).map(k=>[k,$(k).valueAsNumber]));
  request('genre',{genre:$('genre').value,start:+$('start').value,end:+$('end').value,values,page:0,scroll});
}
function renderGenre(){
  $('genre-heading').textContent=lastFilters.genre+' matches';
  $('range').textContent=page.total?(page.offset+1)+'–'+(page.offset+page.tracks.length)+' of '+page.total:'';
  const holder=$('genre-list');
  rows(holder,page.tracks,lastFilters.values,page.offset);
  if(!page.total) {
    holder.innerHTML='<p class="note">No tracks for these years. Try a wider year range or a different genre.</p><button class="outline">Use all years</button>';
    holder.querySelector('button').onclick=()=>{
      $('start').value=config.first;$('end').value=config.last;genreRequest(true);
    };
  }
  document.querySelector('.pager').hidden=page.total<=page.tracks.length;
  $('back').disabled=page.offset===0;
  $('more').disabled=page.offset+page.tracks.length>=page.total;
}
$('preferences').onsubmit=e=>{e.preventDefault();genreRequest(true)};
$('reset').onclick=()=>{resetGenre();genreRequest()};
$('more').onclick=()=>request('genre',{...lastFilters,page:lastFilters.page+1,scroll:true});
$('back').onclick=()=>request('genre',{...lastFilters,page:lastFilters.page-1,scroll:true});

function switchMode(genre){
  closeSearch();
  if(genre) $('selected').querySelector('audio')?.pause();
  else {
    $('genre-list').querySelector('iframe')?.remove();
    $('genre-list').querySelectorAll('.embed').forEach(button=>button.hidden=false);
  }
  $('by-song').setAttribute('aria-pressed',String(!genre));
  $('by-genre').setAttribute('aria-pressed',String(genre));
  $('genre-view').hidden=!genre;
  $('song-view').hidden=genre;
  if(genre&&!page)genreRequest();
  if(!genre&&!current)request('song');
}
$('by-song').onclick=$('brand').onclick=()=>switchMode(false);
$('by-genre').onclick=()=>switchMode(true);
function openGuide(){$('guide').showModal()}
$('about').onclick=$('learn').onclick=openGuide;
$('close').onclick=()=>$('guide').close();
$('guide').onclick=e=>{
  if(e.target!==$('guide'))return;
  const box=e.target.getBoundingClientRect();
  if(e.clientX<box.left||e.clientX>box.right||e.clientY<box.top||e.clientY>box.bottom)e.target.close();
};

window.addEventListener('message',e=>{
  if(e.source!==window.parent || e.data?.type!=='streamlit:render')return;
  const args=e.data.args;
  const initial=!config;
  // Streamlit resends the last render on resize. Keep the current form and expansion state.
  if(!initial && !pending)return;
  if(initial) {
    config=args;
    $('source').hidden=!args.spotify;
    $('coverage').textContent=args.count.toLocaleString('en-US')+' songs · '+args.first+'–'+args.last;
    $('source-note').textContent=args.spotify?'Spotify search provides artwork and track information. Only songs that match the historical catalog have audio features.':'Searching the bundled catalog. Spotify search requires credentials on the server.';
    $('definitions').innerHTML=Object.values(labels).map(([name,desc])=>'<dt>'+name+'</dt><dd>'+desc+'</dd>').join('');
    setupGenre();
    updatePlaceholder();
  }
  if(initial && args.seq) {
    sequence=args.seq;
    switchMode(args.initial==='genre');
    return;
  }
  accept(args);
  if(initial&&args.initial==='genre')switchMode(true);
});
send('componentReady',{apiVersion:1});
send('setFrameHeight',{height:800});
