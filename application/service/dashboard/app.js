const $=id=>document.getElementById(id);
const fmt=(n,d=1)=>n==null||!Number.isFinite(Number(n))?'—':Number(n).toLocaleString('es-AR',{maximumFractionDigits:d});
const date=v=>v?new Date(Number(v)*1000).toLocaleString('es-AR'):'—';
const duration=s=>{s=Number(s||0);return `${Math.floor(s/60)}m ${(s%60).toFixed(1)}s`};
const esc=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const names={frontLowering:'Suspensión: Disminución frontal (cm)',rearLowering:'Suspensión: Disminución trasera (cm)',frontSpring:'Suspensión: Muelles delanteros',frontSprings:'Suspensión: Muelles delanteros',rearSpring:'Suspensión: Muelles traseros',rearSprings:'Suspensión: Muelles traseros',frontDamper:'Suspensión: Amortiguad. delanteros',frontShocks:'Suspensión: Amortiguad. delanteros',rearDamper:'Suspensión: Amortiguadores traseros',rearShocks:'Suspensión: Amortiguadores traseros',frontSwayBar:'Suspensión: Barra oscilación delantera',rearSwayBar:'Suspensión: Barra oscilación trasera',steeringRatio:'Suspensión: Inclinac. ruedas delanteras (Camber) / Dirección',finalDrive:'Unidad motriz: Relación final conducción',brakeBias:'Neumáticos y frenos: Desviación de freno',frontTireGrip:'Neumáticos y frenos: Agarre neumáticos delant.',rearTireGrip:'Neumáticos y frenos: Agarre neumáticos tras.',frontDownforce:'Aerodinámica: Carga Aerod. delantera',rearDownforce:'Aerodinámica: Carga Aerod. trasera',nosDuration:'Nitro: Duración',nosTorque:'Nitro: Potencia'};
const explain={
 frontLowering:{known:'El parámetro corresponde al ajuste de altura delantera. El feed entrega un valor normalizado, no centímetros.',possible:'Un cambio de altura puede alterar centro de gravedad, geometría efectiva y transferencia de carga. El sentido físico del deslizador y el efecto neto sobre el giro todavía deben verificarse en este coche.'},
 rearLowering:{known:'El parámetro corresponde al ajuste de altura trasera. El valor recibido no equivale directamente a centímetros.',possible:'Puede modificar la actitud del chasis y la distribución de carga entre ejes. No se puede deducir de este dato aislado si aumentará o reducirá el sobreviraje.'},
 frontSpring:{known:'Ajuste de resorte delantero; la escala reportada es normalizada.',possible:'La rigidez efectiva influye en el movimiento de suspensión y la transferencia de carga. Sin conocer la conversión del slider ni medir episodios comparables, no asignamos un cambio concreto de agarre.'},
 frontSprings:{known:'Ajuste de resorte delantero; la escala reportada es normalizada.',possible:'La rigidez efectiva influye en el movimiento de suspensión y la transferencia de carga. Sin conocer la conversión del slider ni medir episodios comparables, no asignamos un cambio concreto de agarre.'},
 rearSpring:{known:'Ajuste de resorte trasero; la escala reportada es normalizada.',possible:'Puede modificar cómo se carga y descarga el eje trasero durante aceleración, frenada y curvas. El resultado neto debe medirse.'},
 rearSprings:{known:'Ajuste de resorte trasero; la escala reportada es normalizada.',possible:'Puede modificar cómo se carga y descarga el eje trasero durante aceleración, frenada y curvas. El resultado neto debe medirse.'},
 frontDamper:{known:'Ajuste de amortiguación delantera; no equivale directamente a una fuerza física conocida.',possible:'La amortiguación afecta la velocidad de movimiento de la suspensión, especialmente en transiciones. No permite concluir por sí sola cuánto agarre habrá en una curva estable.'},
 frontShocks:{known:'Ajuste de amortiguación delantera; no equivale directamente a una fuerza física conocida.',possible:'La amortiguación afecta la velocidad de movimiento de la suspensión, especialmente en transiciones. No permite concluir por sí sola cuánto agarre habrá en una curva estable.'},
 rearDamper:{known:'Ajuste de amortiguación trasera; no equivale directamente a una fuerza física conocida.',possible:'Puede alterar la respuesta transitoria del eje trasero al acelerar, frenar o cambiar de dirección. Hace falta comparar maniobras equivalentes.'},
 rearShocks:{known:'Ajuste de amortiguación trasera; no equivale directamente a una fuerza física conocida.',possible:'Puede alterar la respuesta transitoria del eje trasero al acelerar, frenar o cambiar de dirección. Hace falta comparar maniobras equivalentes.'},
 frontSwayBar:{known:'Ajuste de barra estabilizadora delantera; valor normalizado.',possible:'La barra acopla el movimiento de suspensión izquierda/derecha y puede cambiar la distribución de rigidez al rolido entre ejes. El efecto sobre el balance depende también del eje trasero y del resto del conjunto.'},
 rearSwayBar:{known:'Ajuste de barra estabilizadora trasera; valor normalizado.',possible:'La barra acopla el movimiento de suspensión izquierda/derecha y puede cambiar la distribución de rigidez al rolido entre ejes. El resultado depende de la interacción con la barra delantera, resortes y amortiguadores.'},
 steeringRatio:{known:'Ajuste de relación de dirección.',possible:'Puede modificar cuánto ángulo de rueda corresponde a una entrada de dirección y, por tanto, la respuesta y el radio de giro. La escala normalizada no indica por sí sola en qué sentido cambia.'},
 finalDrive:{known:'Ajuste de relación final.',possible:'La relación final multiplica el par en las ruedas en todas las marchas. Una relación numérica más corta suele aumentar fuerza en rueda y RPM a igual velocidad, reduciendo velocidad teórica por marcha; este slider normalizado no revela por sí solo la conversión ni su dirección.'},
 brakeBias:{known:'Ajuste de reparto de frenada.',possible:'Puede cambiar cuánto trabajo de frenado corresponde a cada eje y afectar estabilidad y rotación al frenar. El resultado depende de la distribución real y del agarre disponible.'},
 frontTireGrip:{known:'Ajuste de agarre de neumáticos delanteros.',possible:'Puede cambiar el agarre disponible del eje delantero. El efecto en balance depende también del ajuste trasero y de las condiciones de superficie.'},
 rearTireGrip:{known:'Ajuste de agarre de neumáticos traseros.',possible:'Puede cambiar el agarre disponible del eje trasero. El efecto en balance depende también del ajuste delantero y de las condiciones de superficie.'},
 frontDownforce:{known:'Ajuste de carga aerodinámica delantera.',possible:'La carga aerodinámica puede aumentar la carga normal a velocidad y modificar el balance delantero/trasero; también puede aumentar resistencia. El efecto crece con la velocidad.'},
 rearDownforce:{known:'Ajuste de carga aerodinámica trasera.',possible:'La carga aerodinámica puede aumentar la carga normal a velocidad y modificar el balance delantero/trasero; también puede aumentar resistencia. El efecto crece con la velocidad.'},
 nosDuration:{known:'Ajuste asociado a duración del nitro.',possible:'Puede alterar cuánto dura el impulso disponible. La magnitud y el sentido del slider no se pueden deducir de su valor normalizado.'},
 nosTorque:{known:'Ajuste asociado al aporte de torque del nitro.',possible:'Puede modificar la entrega de fuerza durante el nitro. No se cuantifica sin comparar la curva/telemetría con pruebas equivalentes.'}
};
function explainFor(key){const m=/^(gears|ecu|turbo)\.(\d+)$/.exec(key);if(m&&m[1]==='gears')return {known:`Ajuste normalizado del escalón de la ${Number(m[2])+1}ª marcha. La relación numérica efectiva se lee por separado en car-info.`,possible:'Cambiar una relación modifica el régimen después del cambio y el par en rueda de esa marcha. El resultado concreto depende de la relación real y de la curva de torque.'};if(m)return {known:`Ajuste normalizado ${m[1].toUpperCase()} del punto ${Number(m[2])+1} de la curva.`,possible:'Puede modificar la forma de la entrega de motor en esa zona. No se predice torque ni potencia sin observar cómo cambia la curva reportada por el juego.'};return explain[key]||{known:'El feed reporta este parámetro en una escala normalizada.',possible:'Su efecto mecánico y su dirección no están caracterizados todavía. Necesitamos observar el comportamiento y comparar episodios equivalentes.'}}
let data={summary:null,configs:[],episodes:[],sessions:[],changes:[],current:null,maps:[],mapsLoaded:false,learningCoverage:null,responseProfiles:null,learningDiagnostics:null,runs:[],interactions:null};
let proposed={},selectedParam=null,benchConfigId=null,benchBaselineId=null,interactionVehicleKey=null;
async function get(path){const r=await fetch(path,{cache:'no-store'});if(!r.ok)throw new Error(`${r.status}`);return r.json()}
function toast(msg){$('toast').textContent=msg;$('toast').classList.add('show');setTimeout(()=>$('toast').classList.remove('show'),2600)}
function label(k){const part=/^(gears|ecu|turbo)\.(\d+)$/.exec(k);if(part){const n=Number(part[2])+1;return part[1]==='gears'?`Relación ${n}ª · ajuste`:part[1].toUpperCase()+` · punto ${n}`}return names[k]||k.replace(/([A-Z])/g,' $1').replace(/^./,x=>x.toUpperCase())}
function friendlyLabel(k){const m={frontLowering:'Altura delantera',rearLowering:'Altura trasera',frontSpring:'Resorte delantero',frontSprings:'Resorte delantero',rearSpring:'Resorte trasero',rearSprings:'Resorte trasero',frontDamper:'Amortiguador delantero',frontShocks:'Amortiguador delantero',rearDamper:'Amortiguador trasero',rearShocks:'Amortiguador trasero',frontSwayBar:'Barra estabilizadora delantera',rearSwayBar:'Barra estabilizadora trasera',frontDownforce:'Carga aerodinámica delantera',rearDownforce:'Carga aerodinámica trasera',brakeBias:'Reparto de frenada',frontTireGrip:'Agarre neumático delantero',rearTireGrip:'Agarre neumático trasero',steeringRatio:'Dirección / camber delantero',finalDrive:'Relación final',nosDuration:'Duración del nitro',nosTorque:'Potencia del nitro'};return m[k]||label(k)}
function flattenSliders(sliders){const out=[];for(const [k,v] of Object.entries(sliders||{})){if(Array.isArray(v)){v.forEach((x,i)=>{if(x!==null&&x!==''&&Number.isFinite(Number(x)))out.push([`${k}.${i}`,Number(x)])})}else if(v!==null&&v!==''&&Number.isFinite(Number(v)))out.push([k,Number(v)])}return out}
function valFor(sliders,k){const part=/^(gears|ecu|turbo)\.(\d+)$/.exec(k);if(part)return Number(sliders?.[part[1]]?.[Number(part[2])]??0);if(Object.hasOwn(sliders||{},k))return Number(sliders[k]);const aliases={frontSpring:'frontSprings',frontSprings:'frontSpring',rearSpring:'rearSprings',rearSprings:'rearSpring',frontDamper:'frontShocks',frontShocks:'frontDamper',rearDamper:'rearShocks',rearShocks:'rearDamper'};const a=aliases[k];return a&&Object.hasOwn(sliders||{},a)?Number(sliders[a]):0}
function actualSliders(){return data.current?.sliders||{}}
function activeVehicle(){const c=data.current;return c?.detected?`${c.display_name||c.model} · reglaje ${c.profile}`:'Esperando vehículo…'}
function renderOverview(){const s=data.summary;if(!s)return;$('samples').textContent=fmt(s.totals.samples,0);$('sessions').textContent=fmt(s.totals.sessions,0);$('configs').textContent=fmt(s.totals.configs,0);$('episodes').textContent=fmt(s.totals.episodes,0);$('lastSample').textContent=date(s.last_sample);$('active').textContent=s.active_sessions;$('dbSize').textContent=(s.db_bytes/1048576).toFixed(2)+' MB';$('dbPath').textContent='Archivo local: '+s.db_path;
 const c=data.current;if(c?.detected){$('overviewVehicle').innerHTML=`<div class="vehicle-title">${esc(c.display_name||c.model)}</div><div class="meta-grid"><div><label>Reglaje Dyno activo</label><strong>${esc(c.profile)}</strong></div><div><label>Velocidad última muestra</label><strong>${fmt(c.speed_kmh)} km/h</strong></div><div><label>RPM</label><strong>${fmt(c.rpm,0)}</strong></div><div><label>Tipo de carrera</label><strong>${esc(c.race_kind||'No informado por el feed')}</strong></div><div><label>Marcha</label><strong>${esc(c.gear??'—')}</strong></div><div><label>Mapa / zona</label><strong>${esc(c.map||'—')} / ${esc(c.area||'—')} · ${esc(c.track_name||'track —')}</strong></div><div><label>Última señal</label><strong>${date(c.received_at)}</strong></div></div>`}else $('overviewVehicle').innerHTML='<div class="empty">Todavía no hay telemetría reciente. Abrí NFSU2 y entrá al mundo.</div>';
 $('recentEpisodes').innerHTML=data.episodes.slice(0,5).map(e=>`<div class="compact-row"><div><b>${esc(e.activity)}</b><small>${esc(e.model)} · reglaje ${esc(e.profile)} · ${date(e.started_at)}</small></div><strong>${fmt(e.avg_speed_kmh)} km/h</strong></div>`).join('')||'<div class="empty">Todavía no hay episodios.</div>';
}
function groupForKey(k){
 if(/^ecu\.|^turbo\./.test(k))return 'hidden';
 if(['frontLowering','rearLowering'].includes(k))return 'Altura';
 if(['frontSprings','rearSprings','frontSpring','rearSpring'].includes(k))return 'Muelles';
 if(['frontShocks','rearShocks','frontDamper','rearDamper'].includes(k))return 'Amortiguadores';
 if(['frontSwayBar','rearSwayBar'].includes(k))return 'Barras estabilizadoras';
 if(['frontDownforce','rearDownforce'].includes(k))return 'Aerodinámica';
 if(['frontTireGrip','rearTireGrip','brakeBias'].includes(k))return 'Ruedas';
 if(k==='steeringRatio')return 'Dirección';
 if(k==='finalDrive')return 'Transmisión';
 if(/^gears\./.test(k))return 'hidden';
 if(['nosDuration','nosTorque'].includes(k))return 'Nitro';
 return 'Otros parámetros';
}
const currentGroupOrder=['Altura','Muelles','Amortiguadores','Barras estabilizadoras','Camber','Aerodinámica','Ruedas','Dirección','Transmisión','Nitro','Otros parámetros'];
function groupedEntries(entries){const groups={};for(const entry of entries){const group=groupForKey(entry[0]);if(group==='hidden')continue;(groups[group]??=[]).push(entry)}return groups}
function flattenCamber(value,prefix='stance'){
 const out=[];if(!value||typeof value!=='object')return out;
 for(const [k,v] of Object.entries(value)){const path=`${prefix}.${k}`;if(/camber/i.test(k)){if(Array.isArray(v))v.forEach((x,i)=>{if(Number.isFinite(Number(x)))out.push([`${path}.${i}`,Number(x)])});else if(v!==null&&v!==''&&Number.isFinite(Number(v)))out.push([path,Number(v)])}else if(v&&typeof v==='object')out.push(...flattenCamber(v,path))}
 return out;
}
function renderReadGroup(title,entries){if(!entries.length)return '';return `<section class="setting-group"><div class="setting-group-head"><h3>${esc(title)}</h3><span>${entries.length} ${entries.length===1?'parámetro':'parámetros'}</span></div><div class="slider-grid">${entries.map(([k,v])=>`<div class="slider-read"><span>${esc(label(k))}</span><strong>${fmt(v,3)}</strong><div class="track"><i style="left:${((v+1)/2)*100}%"></i></div></div>`).join('')}</div></section>`}
function renderCurrent(){const c=data.current;if(!c?.detected){$('currentMeta').innerHTML='';$('currentSliders').innerHTML='<div class="empty">Esperando una muestra válida del vehículo.</div>';$('configIdentity').textContent='—';return}
 $('currentMeta').innerHTML=[['Vehículo',c.display_name||c.model],['Reglaje Dyno activo',c.profile],['Tipo de carrera',c.race_kind||'No informado por el feed'],['Mapa / zona',`${c.map||'—'} / ${c.area||'—'}`],['Pista',c.track_name||`Track ${c.track??'—'}`],['Masa informada (feed)',c.mass==null?'No disponible':fmt(c.mass,2)],['Última detección',date(c.received_at)]].map(([k,v])=>`<div><label>${esc(k)}</label><strong>${esc(v)}</strong></div>`).join('');
 const currentEntries=flattenSliders(c.sliders);
 const groups=groupedEntries(currentEntries);
 const camber=flattenCamber(c.car_info?.stance);
 if(camber.length)groups.Camber=camber;
 $('currentSliders').innerHTML=currentGroupOrder.map(g=>renderReadGroup(g,groups[g]||[])).join('')||'<div class="empty">El feed todavía no reportó reglajes compatibles con estas secciones.</div>';
 $('configIdentity').textContent=`${c.vehicle_key} · ${c.profile} · config #${c.config_id}`;
}
function benchControl(k,base){const actual=valFor(actualSliders(),k),p=Number(proposed[k]??actual),changed=Math.abs(p-actual)>.0001;return `<div class="bench-control ${changed?'changed':''}"><div class="control-top"><button class="param-name" data-param="${esc(k)}">${esc(label(k))}</button><span class="actual-value">ACTUAL ${fmt(actual,2)}</span><strong class="proposal-value">${fmt(p,2)}</strong></div><small class="subline">DEFAULT ${fmt(base,2)}</small><input type="range" min="-1" max="1" step="0.01" value="${p}" data-slider="${esc(k)}" aria-label="Propuesta ${esc(label(k))}"><div class="range-labels"><span>-1.00</span><span>0</span><span>+1.00</span></div><div class="mini-track"><i class="actual-marker" style="left:${(actual+1)*50}%"></i><i class="proposal-marker" style="left:${(p+1)*50}%"></i></div></div>`}
function renderBenchBaseline(){
 const c=data.current;if(!c?.detected){$('baselineStatus').textContent='Esperando la configuración real del vehículo.';$('saveBaseline').disabled=true;$('baselineDiff').innerHTML='<div class="empty">Esperando configuración.</div>';return}
 const baseline=c.baseline;const fresh=(Date.now()/1000-Number(c.received_at||0))<=30;
 const compatible=baseline?.build_compatible!==false&&baseline?.profile_compatible!==false;
 $('baselineStatus').textContent=baseline
  ?(compatible?`Default confirmado · guardado ${date(baseline.captured_at)} · origen config #${baseline.source_config_id}.`:baseline.profile_compatible===false?`Default conservado de otro perfil Dyno (${esc(baseline.profile)}) · guardado ${date(baseline.captured_at)}. No se mezcla con el perfil actual.`:`Default conservado de otro paquete mecánico · guardado ${date(baseline.captured_at)}. No se mezcla con el paquete actual.`)
  :'Todavía no hay un Default para este vehículo y perfil. Guardalo únicamente cuando esté en la configuración que querés tomar como referencia.';
 $('saveBaseline').disabled=!fresh;
 $('saveBaseline').textContent=baseline?(compatible?'Cambiar Default':'Guardar Default para este paquete/perfil'):'Guardar Default';
 $('saveBaseline').title=fresh?'Guarda la configuración detectada como referencia del Banco de pruebas.':'Esperando una lectura reciente del juego fuera del Dyno.';
 const currentEntries=flattenSliders(c.sliders);
 if(!baseline){$('baselineDiff').innerHTML='<div class="empty">Cuando guardes el Default, acá vas a ver cuánto se aparta el vehículo de la referencia.</div>';return}
 const baseMap=new Map(flattenSliders(baseline.sliders));
 const diffs=currentEntries.filter(([k,v])=>baseMap.has(k)&&Math.abs(v-baseMap.get(k))>.0005).map(([k,v])=>({key:k,current:v,base:baseMap.get(k),delta:v-baseMap.get(k)}));
 const groups=groupedEntries(diffs.map(d=>[d.key,d.current]));
 const rows=currentGroupOrder.filter(g=>g!=='Camber').map(g=>{const keys=new Set((groups[g]||[]).map(x=>x[0]));const items=diffs.filter(d=>keys.has(d.key));return items.length?'<section class="baseline-diff-group"><h4>'+esc(g)+'</h4>'+items.map(d=>'<div class="baseline-diff-row"><span>'+esc(label(d.key))+'</span><span>Default '+fmt(d.base,3)+'</span><span>Actual '+fmt(d.current,3)+'</span><b class="'+(d.delta>0?'positive':'negative')+'">'+(d.delta>0?'+':'')+fmt(d.delta,3)+'</b></div>').join('')+'</section>':''}).join('');
 $('baselineDiff').innerHTML='<div class="baseline-diff-summary"><strong>'+diffs.length+'</strong> parámetros distintos del Default</div>'+(rows||'<div class="empty">La configuración actual coincide con el Default.</div>');
}
function setupBench(){renderBenchBaseline();const c=data.current;if(!c?.detected){$('benchControls').innerHTML='<div class="empty">Esperando la configuración real del vehículo.</div>';return}
 const baseline=c.baseline;if(!baseline){$('benchControls').innerHTML='<div class="empty">Guardá el Default desde esta pestaña para habilitar las propuestas.</div>';$('benchNotice').textContent='Primero guardá una referencia Default desde el Banco de pruebas.';return}
 const baseMap=new Map(flattenSliders(baseline.sliders));const entries=flattenSliders(c.sliders).filter(([k])=>groupForKey(k)!=='hidden'&&baseMap.has(k));
 if(!entries.length){$('benchControls').innerHTML='<div class="empty">No hay parámetros coincidentes entre Default y Actual.</div>';return}
 $('benchNotice').textContent=baseline.build_compatible===false||baseline.profile_compatible===false
  ?'El Default pertenece a otro paquete o perfil y se conserva solo como referencia. La estimación se calcula desde Actual hacia Propuesto dentro del paquete activo.'
  :'Default y Actual se muestran por separado. La estimación compara configuraciones que difieren en un único slider; no exige repetir la misma actividad, superficie, mapa o dispositivo.';
 for(const [k,v] of entries)if(!(k in proposed))proposed[k]=Number(v);
 const groups=groupedEntries(entries);
 $('benchControls').innerHTML=currentGroupOrder.filter(g=>g!=='Camber').map(g=>{const items=groups[g]||[];return items.length?'<section class="bench-setting-group"><div class="setting-group-head"><h3>'+esc(g)+'</h3><span>'+items.length+' controles</span></div><div class="bench-controls">'+items.map(([k,v])=>benchControl(k,v)).join('')+'</div></section>':''}).join('');
 $('benchControls').querySelectorAll('input[data-slider]').forEach(el=>el.addEventListener('input',()=>{const k=el.dataset.slider;proposed[k]=Number(el.value);selectedParam=k;const card=el.closest('.bench-control');const base=valFor(baseline.sliders,k);card.classList.toggle('changed',Math.abs(proposed[k]-valFor(actualSliders(),k))>.0001);card.querySelector('.proposal-value').textContent=fmt(proposed[k],2);card.querySelector('.proposal-marker').style.left=((proposed[k]+1)*50)+'%';renderEffect();}));
 $('benchControls').querySelectorAll('button[data-param]').forEach(el=>el.addEventListener('click',()=>{selectedParam=el.dataset.param;renderEffect();}));
 if(!selectedParam||!entries.some(([k])=>k===selectedParam))selectedParam=entries[0][0];renderEffect();
}
let benchPredictionTimer=null,benchPredictionRequest=0,benchSteerPct=100,benchMassCoeff=0;
function buildProposalSliders(actual){
 const result=JSON.parse(JSON.stringify(actual||{}));
 for(const [path,value] of Object.entries(proposed)){
  const match=/^([^\.]+)\.(\d+)$/.exec(path);
  if(match&&Array.isArray(result[match[1]]))result[match[1]][Number(match[2])]=value;
  else if(!path.includes('.'))result[path]=value;
 }
 return result;
}
function renderBenchPredictions(result){
 const host=$('benchPredictionResults');if(!host)return;
 const visibleMetrics=new Set(['speed_avg_kmh','speed_peak_kmh','positive_accel_g','front_slip_long_abs','rear_slip_long_abs','front_grip_feed','rear_grip_feed','braking_decel_g']);
 const effects=(result.effects||[]).filter(effect=>visibleMetrics.has(effect.metric));
 const observed=result.observed_behavior||{};
 const observedByMetric=new Map((observed.metrics||[]).map(metric=>[metric.metric,metric]));
 const rows=effects.map(effect=>{
  const measured=observedByMetric.get(effect.metric);
  const measuredUnit=measured?.unit==='feed'?'':' '+(measured?.unit||'');
  const measuredValue=measured?.value==null?'—':fmt(measured.value,2)+measuredUnit;
  const item=(effect.contributions||[])[0]||{};
  const multi=(result.changed_parameters||[]).length>1;
  let estimate='<b>—</b>',detail='';
  if(multi){detail='Efecto conjunto sin modelo validado';}
  else if(item.status==='quantified'){
   const sign=item.trend==='+'?'+':item.trend==='-'?'−':'';
   const unit=effect.unit==='feed'?'':' '+effect.unit;
   estimate='<b>'+sign+fmt(Math.abs(item.delta||0),2)+unit+'</b>'+(item.percent===null?'':'<small>'+sign+fmt(Math.abs(item.percent),1)+'%</small>');
   detail='Confianza '+esc(item.confidence||'baja');
  }else if(item.status==='trend'){
   estimate='<b>'+(item.trend==='+'?'+ tendencia':item.trend==='-'?'− tendencia':'= sin cambio')+'</b>';
   detail='Confianza '+esc(item.confidence||'baja');
  }else if(item.status==='unchanged'){estimate='<b>=</b>';}
  else{estimate='<b>'+(item.status==='out_of_range'?'Fuera de rango':item.status==='inconsistent'?'Inconsistente':'—')+'</b>';detail=item.reason?esc(item.reason):'';}
  return '<div class="bench-metric-row bench-comparison-row"><div class="bench-metric-name"><strong>'+esc(effect.label)+'</strong></div><div class="bench-metric-result"><b>'+measuredValue+'</b><small>'+(measured?fmt(measured.episode_count||0,0)+' episodios':'Sin datos')+'</small></div><div class="bench-metric-result">'+estimate+(detail?'<small>'+detail+'</small>':'')+'</div></div>';
 }).join('');
 const observedScope=observed.available
  ?'Configuración histórica predominante: '+esc(observed.profile||'perfil desconocido')+' · '+fmt(observed.sample_count||0,0)+' muestras · '+fmt(observed.episode_count||0,0)+' episodios aptos · '+fmt(observed.context_count||0,0)+' contextos · paquete '+esc(String(observed.build_hash||'').slice(0,8)||'—')
  :'No hay episodios completos suficientes para calcular promedios descriptivos.';
 const historyEvidence='Historial del vehículo: '+fmt(result.raw_samples_total||0,0)+' muestras totales · '+fmt(result.eligible_samples_total||0,0)+' aptas · '+fmt(result.configurations_available||0,0)+' configuraciones';
 const q=result.quality_diagnostics||{}, epi=q.episode_qualification||{};
 const reasonNames={'valid':'Aptas','impact':'Impacto','hard-impact':'Impacto fuerte','post-impact recovery':'Recuperación postimpacto','light-contact sample':'Contacto leve','airborne':'En el aire','insufficient wheel contact':'Contacto insuficiente','autopilot':'Autopiloto','replay':'Repetición','legacy-no-quality-filter':'Sin clasificación heredada','sin motivo':'Sin motivo'};
 const qualityRows=(items)=>Array.isArray(items)&&items.length?items.map(x=>'<div class="bench-diagnostic-row"><span>'+esc(reasonNames[x.reason]||x.reason)+'</span><b>'+fmt(x.total,0)+'</b><small>'+fmt(x.eligible,0)+' aptas</small></div>').join(''):'<p class="micro">Sin muestras registradas en este alcance.</p>';
 const scopeEligible=Number(q.current_scope_eligible_samples??result.current_scope_eligible_samples??0);
 const scopeTraining=Number(q.current_scope_training_samples??result.sample_rows_used??0);
 const comparisonEvidence='Comparación actual: '+fmt(result.current_scope_raw_samples||0,0)+' muestras brutas · '+fmt(scopeEligible,0)+' aptas por calidad · '+fmt(scopeTraining,0)+' con episodio para análisis · '+fmt(result.current_scope_configurations||0,0)+' configuraciones · '+fmt(result.qualified_episodes||0,0)+' episodios aptos · '+fmt(result.qualified_contexts||0,0)+' contextos · '+fmt(result.matched_pair_count||0,0)+' pares comparables';
 const truncation=result.truncated?' · historial limitado a las 200.000 muestras elegibles más recientes':'';
 const identity=result.capture_identity||{}, identityParts=identity.components||{};
 const identitySummary='<div class="bench-identity"><b>Identidad consultada</b><small>Vehículo <code>'+esc(identity.vehicle_key||'—')+'</code> · config #'+fmt(identity.config_id||0,0)+' · origen '+esc(identity.source||'—')+'</small><small>Paquete <code>'+esc(identity.build_hash||'—')+'</code> · perfil <code>'+esc(identity.profile||'—')+'</code></small><small>Campos para construir el paquete: transmisión '+(identityParts.drivetrain_present?'presente':'ausente')+' · upgrades '+fmt(identityParts.upgrades_count||0,0)+' · marchas '+fmt(identityParts.gears_count||0,0)+' · relaciones '+fmt(identityParts.gear_ratios_count||0,0)+' · masa '+(identityParts.mass_present?'presente':'ausente')+'</small></div>';
 const scopeRows=Array.isArray(identity.scopes)?identity.scopes.filter(x=>x.raw_samples>0).slice(0,8):[];
 const scopeTable=scopeRows.length?'<div class="bench-scope-list"><b>Paquetes/perfiles registrados para este vehículo</b>'+scopeRows.map(x=>'<div class="bench-scope-row"><span><code>'+esc(x.build_hash||'—')+'</code> · <code>'+esc(x.profile||'—')+'</code><small>'+esc(x.match||'')+'</small></span><b>'+fmt(x.raw_samples,0)+' brutas</b><small>'+fmt(x.eligible_samples,0)+' aptas · '+fmt(x.training_samples,0)+' con episodio · '+fmt(x.configurations,0)+' configs</small></div>').join('')+'</div>':'<p class="micro">No hay otros alcances registrados para esta identidad de vehículo.</p>';
 const diagnostics='<section class="bench-diagnostics"><div class="bench-diagnostics-title">DIAGNÓSTICO DE CAPTURA Y ELEGIBILIDAD</div>'+identitySummary+scopeTable+'<div class="bench-diagnostics-grid"><div><b>Historial del vehículo</b><small>'+fmt(result.raw_samples_total||0,0)+' brutas · '+fmt(result.eligible_samples_total||0,0)+' aptas por calidad</small>'+qualityRows(q.vehicle)+'</div><div><b>Paquete y perfil actuales</b><small>'+fmt(q.current_scope_raw_samples||0,0)+' brutas · '+fmt(scopeEligible,0)+' aptas · '+fmt(scopeTraining,0)+' con episodio</small>'+qualityRows(q.current_scope)+'</div></div><div class="bench-diagnostics-foot">Contextos candidatos: '+fmt(epi.candidate_contexts||0,0)+' · aptos: '+fmt(epi.qualified_contexts||0,0)+' · descartados por menos de '+fmt(q.minimum_episode_samples||8,0)+' muestras: '+fmt(epi.too_few_samples_contexts||0,0)+' · duración inferior a '+fmt(q.minimum_episode_seconds||0.6,2)+' s: '+fmt(epi.too_short_duration_contexts||0,0)+'. Episodios aptos únicos: '+fmt(epi.qualified_episodes||0,0)+'.</div></section>';
 const lateral=result.lateral_model||{}, adaptation=lateral.vehicle_adaptation||{};
 const mappingRows=(lateral.slider_mapping||[]).map(x=>'<tr><td>'+esc(x.label)+'</td><td>'+fmt(x.requested_normalized,4)+'</td><td>'+fmt(x.setup_byte,0)+'</td><td>'+fmt(x.encoded_normalized,2)+'</td></tr>').join('');
 const mappingPanel=mappingRows?'<details class="bench-slider-mapping"><summary>Conversión provisional a valores del juego · '+(lateral.slider_mapping||[]).length+' parámetros</summary><div class="table-wrap"><table><thead><tr><th>Parámetro</th><th>Propuesto</th><th>Byte 0–200</th><th>Codificado</th></tr></thead><tbody>'+mappingRows+'</tbody></table></div><p class="micro">Codificación base documentada: byte = redondear(100 + 100 × valor normalizado); cada byte equivale a 0,01. Esto aún no aplica los límites particulares de cada coche y piezas instaladas: esos límites dependen de los registros de ajuste de GLOBALB.BUN. La columna no garantiza que el valor esté habilitado en tu Dyno.</p></details>':'';
 const lateralRows=(lateral.bands||[]).map(b=>'<div class="bench-metric-row"><div class="bench-metric-name"><strong>'+esc(String(b.band||'').toUpperCase())+' · '+fmt(b.speed_kmh,0)+' km/h</strong></div><div class="bench-metric-result"><b>'+fmt(b.pred_slip_model_units,4)+'</b><small>Slip estimado · escala del modelo</small><small>Balance proxy '+fmt(b.pred_balance_proxy,3)+' · yaw proxy '+fmt(b.pred_yaw_proxy,3)+'</small></div><div class="bench-metric-result"><b>'+fmt(b.trend_pct,1)+'%</b><small>'+esc(b.trend==='up'?'Aumenta al sostener':b.trend==='down'?'Disminuye al sostener':'Sin cambio relevante')+'</small></div></div>').join('');
 const lateralPanel=lateral.available?'<section class="bench-lateral-model"><h4 class="bench-subheading">PREDICCIÓN LATERAL · MODELO EXPERIMENTAL</h4><p class="micro">Estimación previa a conducir; no utiliza promedios de curvas históricas.</p><div class="bench-model-meta"><span>Tracción <b>'+esc(adaptation.drivetrain||'—')+'</b> · '+esc(adaptation.drivetrain_source||'')+'</span><span>Masa efectiva <b>'+fmt(adaptation.mass_kg,1)+' kg</b> · '+esc(adaptation.mass_source||'')+'</span><span>Rigidez F/R <b>'+fmt(lateral.suspension_balance?.kF,3)+' / '+fmt(lateral.suspension_balance?.kR,3)+'</b></span><label>Entrada de dirección <select id="benchSteerPct"><option value="50" '+(Number(lateral.steer_pct)===50?'selected':'')+'>50%</option><option value="100" '+(Number(lateral.steer_pct)===100?'selected':'')+'>100%</option></select></label><label>Acoplamiento de masa <select id="benchMassCoeff"><option value="0" '+(Number(adaptation.mass_coeff)===0?'selected':'')+'>0.00 · base</option><option value="0.08" '+(Number(adaptation.mass_coeff)===0.08?'selected':'')+'>0.08 · experimental</option></select></label></div>'+mappingPanel+'<div class="bench-comparison-head"><span>BANDA</span><span>SLIP ESTIMADO</span><span>TENDENCIA</span></div><div class="bench-metric-list">'+lateralRows+'</div><p class="micro">Coeficientes base Mustang GT. FWD/AWD son perfiles heurísticos iniciales. Acoplamiento directo de masa configurable: massCoeff = '+fmt(adaptation.mass_coeff,2)+'. Los proxies no sustituyen señales reales del feed.</p></section>':'';
 host.innerHTML='<div class="bench-results-head"><span class="eyebrow">HISTORIAL DEL VEHÍCULO</span><small>'+historyEvidence+'</small></div>'+
  lateralPanel+
  '<h4 class="bench-subheading">ESTADÍSTICAS HISTÓRICAS COMPLEMENTARIAS</h4><p class="micro">'+observedScope+'</p>'+
  '<div class="bench-comparison-head"><span>INDICADOR</span><span>MEDIDO</span><span>CAMBIO ESTIMADO VS ACTUAL</span></div>'+
  '<div class="bench-metric-list">'+(rows||'<p class="bench-effect-empty">No hay indicadores disponibles.</p>')+'</div>'+
  diagnostics+
  '<p class="micro">'+comparisonEvidence+truncation+'</p><p class="micro">'+esc(result.note||'')+'</p>'+
  '<p class="micro">La columna Medido describe la configuración histórica predominante; no es una predicción. Las cifras de agarre son lecturas directas del feed, no coeficientes físicos calibrados.</p>';
 host.querySelector('#benchSteerPct')?.addEventListener('change',event=>{benchSteerPct=Number(event.target.value)||100;requestBenchPrediction();});
 host.querySelector('#benchMassCoeff')?.addEventListener('change',event=>{benchMassCoeff=Number(event.target.value)||0;requestBenchPrediction();});
}
function requestBenchPrediction(){
 const c=data.current;if(!c?.detected||!c.baseline)return;
 if(benchPredictionTimer)window.clearTimeout(benchPredictionTimer);
 const request=++benchPredictionRequest;
 const proposal=buildProposalSliders(c.sliders);
 const host=$('benchPredictionResults');if(host)host.innerHTML='<p class="muted">Calculando respuesta desde los perfiles históricos del vehículo…</p>';
 benchPredictionTimer=window.setTimeout(async()=>{
  try{
   const response=await fetch('/api/bench/predict',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({proposed:proposal,steer_pct:benchSteerPct,mass_coeff:benchMassCoeff}),cache:'no-store'});
   const body=await response.json();if(!response.ok)throw new Error(body.error||'No se pudo calcular');
   if(request!==benchPredictionRequest)return;
   renderBenchPredictions(body);
  }catch(error){if(request!==benchPredictionRequest)return;if(host)host.innerHTML='<p class="bench-effect-empty">No se pudo calcular: '+esc(error.message||String(error))+'</p>';}
 },400);
}
function renderEffect(){const c=data.current;if(!c?.detected||!selectedParam||!c.baseline)return;const host=$('benchPredictionResults');if(host)host.innerHTML='<p class="muted">Actualizando la estimación del vehículo…</p>';requestBenchPrediction();}
function renderBench(){setupBench()}
function populateFilters(){const acts=[...new Set(data.episodes.map(e=>e.activity))],maps=[...new Set(data.episodes.map(e=>e.map).filter(Boolean))],areas=[...new Set(data.episodes.map(e=>e.area).filter(Boolean))],vehicles=[...new Set(data.episodes.map(e=>e.model))];for(const [id,vals] of [['filterActivity',acts],['filterMap',maps],['filterArea',areas],['filterVehicle',vehicles]]){const el=$(id),old=el.value;el.innerHTML='<option value="">'+(id==='filterActivity'?'Todas':id==='filterMap'?'Todos':'Todos')+'</option>'+vals.map(v=>`<option value="${esc(v)}">${esc(v)}</option>`).join('');el.value=old}}
function activityName(v){const names={'acceleration':'Aceleración','braking':'Frenada','cruise':'Crucero','coasting':'Rodaje','handbrake':'Freno de mano','turn-left':'Curva izquierda','turn-right':'Curva derecha','turn-drift-left':'Derrape a izquierda','turn-drift-right':'Derrape a derecha','spin-left':'Trompo / rotación izquierda','spin-right':'Trompo / rotación derecha','airborne/contact':'Salto o contacto','impact':'Impacto','stopped':'Detenido'};return names[v]||v||'—'}
function phaseName(v){const names={'accelerating':'Acelerando','braking':'Frenando','coasting':'Sin acelerar','handbrake':'Freno de mano','none':'Sin pedal dominante'};return names[v]||v||'—'}
function renderEpisodes(){const a=$('filterActivity').value,m=$('filterMap').value,z=$('filterArea').value,v=$('filterVehicle').value;const rows=data.episodes.filter(e=>(!a||e.activity===a)&&(!m||e.map===m)&&(!z||e.area===z)&&(!v||e.model===v));$('episodeCount').textContent=`${rows.length} episodios`;$('episodeRows').innerHTML=rows.length?rows.map(e=>`<tr><td>${date(e.started_at)}</td><td><b>${esc(activityName(e.activity))}</b><small class="subline">${esc(phaseName(e.input_mode))}</small></td><td>${esc(e.model)}<small class="subline">${esc(e.profile)}</small></td><td>${esc(e.map||'—')}<small class="subline">${esc(e.track_name||`Track ${e.track??'—'}`)} · ${esc(e.area||'—')} · ${esc(e.race_kind||'modo libre')}</small></td><td>${duration(e.duration_s)}</td><td>${fmt(e.avg_speed_kmh)} km/h</td><td>${fmt(e.avg_front_slip,2)} / ${fmt(e.avg_rear_slip,2)} m/s</td><td>${fmt(e.avg_yaw_abs_dps)} °/s</td></tr>`).join(''):'<tr><td colspan="8" class="empty">No hay episodios que coincidan con estos filtros.</td></tr>'}
function surfaceColor(kind){const k=String(kind||'').toLowerCase();if(k.includes('road')||k.includes('asphalt')||k.includes('street'))return '#42c5ff';if(k.includes('grass'))return '#79c96b';if(k.includes('dirt')||k.includes('mud'))return '#c58b54';if(k.includes('sand'))return '#e5c66b';if(k.includes('water'))return '#4d91df';if(k.includes('concrete'))return '#b8c3d1';return '#a78bfa'}
function routeSvg(cells=[]){const terrain=(Array.isArray(cells)?cells:[]).filter(p=>Number.isFinite(Number(p.x))&&Number.isFinite(Number(p.y)));if(!terrain.length)return '';const all=terrain.map(c=>[c.x,c.y]);const xs=all.map(p=>Number(p[0])),ys=all.map(p=>Number(p[1])),minX=Math.min(...xs),maxX=Math.max(...xs),minY=Math.min(...ys),maxY=Math.max(...ys),dx=maxX-minX||1,dy=maxY-minY||1;const mapPoint=p=>[(5+(Number(p[0])-minX)/dx*90).toFixed(1),(95-(Number(p[1])-minY)/dy*90).toFixed(1)];const dots=terrain.map(c=>{const q=mapPoint([c.x,c.y]),alpha=Math.max(.24,Math.min(.88,Number(c.elevation_alpha)||.72));return '<circle cx="'+q[0]+'" cy="'+q[1]+'" r="3.2" fill="'+surfaceColor(c.surface)+'" fill-opacity="'+alpha+'"><title>'+esc(c.surface_detail||c.surface)+' · '+fmt(c.wheel_observations,0)+' lecturas · Z vehículo '+(c.elevation_m==null?'—':fmt(c.elevation_m,2)+' m')+'</title></circle>'}).join('');return '<svg class="route-preview" viewBox="0 0 100 100" role="img" aria-label="Superficies observadas por las ruedas"><defs><filter id="terrainSoft"><feGaussianBlur stdDeviation=".20"/></filter></defs><g filter="url(#terrainSoft)">'+dots+'</g></svg>'}
let selectedLearningParam=null;
function renderLearning(){
 const l=data.learningCoverage;
 if(!l){$('learningCoverageStatus').textContent='El resumen se calcula cuando abrís esta pestaña.';$('learningCoverageGrid').innerHTML='<div class="empty">Todavía no se consultó la cobertura.</div>';$('learningVehicleMeta').innerHTML='';$('learningCoverageDetail').innerHTML='';return}
 if(!l.available){$('learningCoverageStatus').textContent=l.reason||'Todavía no hay datos suficientes.';$('learningCoverageGrid').innerHTML='<div class="empty">Muestras elegibles: <b>'+fmt(l.eligible_samples,0)+'</b> · Episodios candidatos: <b>'+fmt(l.candidate_episodes,0)+'</b> · Episodios aptos: <b>'+fmt(l.qualified_episodes,0)+'</b><br><small>'+esc(l.qualification_rule||'El motor no encontró episodios aptos.')+'</small></div>';$('learningVehicleMeta').innerHTML='';$('learningCoverageDetail').innerHTML='';return}
 $('learningCoverageStatus').textContent=l.scope_fallback?(l.scope_note||'Se muestran registros anteriores del mismo vehículo.'):'Cobertura calculada a partir de configuraciones que cuentan con episodios válidos. No se cuentan fotogramas como pruebas independientes.';
 $('learningVehicleMeta').innerHTML=[['Vehículo',l.vehicle],['Reglaje Dyno',l.profile],['Episodios aptos',fmt(l.qualified_episodes,0)],['Configuraciones estudiadas',fmt(l.configurations,0)]].map(([k,v])=>'<div><label>'+esc(k)+'</label><strong>'+esc(v)+'</strong></div>').join('');
 const groups=groupedEntries((l.parameters||[]).filter(p=>groupForKey(p.key)!=='hidden').map(p=>[p.key,p]));
 const html=currentGroupOrder.filter(g=>g!=='Camber').map(group=>{
  const items=(groups[group]||[]).map(x=>x[1]);
  if(!items.length)return '';
  return '<section class="learning-category"><div class="learning-category-title">'+esc(group)+'</div><div class="learning-coverage-grid">'+items.map(p=>{
   const selected=p.key===selectedLearningParam;
   const observed=(p.observed_values||[]).map(v=>'<span class="learning-value observed">'+fmt(v,3)+'</span>').join('');
   const pending=(p.pending_values||[]).map(v=>'<span class="learning-value pending">'+fmt(v,2)+'</span>').join('');
   const recs=(data.responseProfiles?.recommendations||[]).filter(r=>r.parameter===p.key).slice(0,3);
   const recHtml=recs.length?'<div class="learning-recommendations"><b>Más información · configuraciones que necesitan más datos</b>'+recs.map(r=>{const vals=flattenSliders(r.candidate_config?.sliders||{}).map(([k,v])=>friendlyLabel(k)+': '+fmt(v,2)).join(' · ');return '<div class="learning-recommendation"><strong>Valor '+fmt(r.value,3)+' · '+fmt(r.sample_count,0)+' muestras</strong><small>Combinación registrada con menor cobertura: '+esc(vals)+'</small></div>'}).join('')+'</div>':'<div class="learning-recommendations"><b>Más información</b><small>Todavía no hay una combinación específica que el sistema pueda señalar para este parámetro.</small></div>';
   const detail='<div class="learning-detail learning-inline-detail-card"><div class="learning-detail-stats"><div><small>Cobertura</small><strong>'+fmt(p.coverage_percent,0)+'%</strong></div><div><small>Tramos observados</small><strong>'+fmt(p.observed_bins,0)+' / '+fmt(p.total_bins,0)+'</strong></div><div><small>Episodios aptos</small><strong>'+fmt(p.episode_count,0)+'</strong></div><div><small>Configuraciones</small><strong>'+fmt(p.configuration_count,0)+'</strong></div></div><div class="learning-detail-columns"><div><b>Valores observados</b><div class="learning-values">'+(observed||'<span class="muted">Sin valores observados.</span>')+'</div></div><div><b>Tramos pendientes de explorar</b><div class="learning-values">'+(pending||'<span class="muted">No quedan tramos pendientes.</span>')+'</div></div></div><div class="notice">Los valores pendientes son puntos representativos de 25 tramos de la escala normalizada −1 a +1. No son posiciones exactas del slider ni garantizan por sí solos el efecto de cada ajuste.</div><div class="learning-confidence"><b>Confianza de predicción:</b> sin modelo específico validado. La cobertura no se interpreta como confianza.</div>'+recHtml+'</div>';
   return '<div class="learning-param-shell'+(selected?' expanded':'')+'"><button type="button" class="learning-param-card'+(selected?' selected':'')+'" data-learning-param="'+esc(p.key)+'" aria-expanded="'+String(selected)+'"><span class="learning-param-head"><b>'+esc(friendlyLabel(p.key))+'</b><strong>'+fmt(p.coverage_percent,0)+'%</strong></span><span class="learning-game-label">'+esc(label(p.key))+'</span><span class="learning-progress"><i style="width:'+Math.max(0,Math.min(100,Number(p.coverage_percent)||0))+'%"></i></span><span class="learning-param-meta"><span>'+fmt(p.observed_bins,0)+' / '+fmt(p.total_bins,0)+' tramos</span><span>'+(selected?'Contraer ↑':'Ver detalle ↓')+'</span></span></button><div class="learning-inline-detail" aria-hidden="'+String(!selected)+'"><div class="learning-inline-detail-inner">'+detail+'</div></div></div>';
  }).join('')+'</div></section>';
 }).join('');
 $('learningCoverageGrid').innerHTML=html||'<div class="empty">No hay parámetros compatibles para mostrar.</div>';
 $('learningCoverageGrid').classList.toggle('learning-focus-mode',!!selectedLearningParam);
 $('learningCoverageGrid').querySelectorAll('[data-learning-param]').forEach(button=>button.addEventListener('click',()=>{selectedLearningParam=selectedLearningParam===button.dataset.learningParam?null:button.dataset.learningParam;renderLearning()}));
 $('learningCoverageDetail').innerHTML='';
}
function renderLearningDiagnostics(d){
 if(!d)return;
 $('learnEligible').textContent=fmt(d.eligible_samples,0);
 $('learnExcluded').textContent=fmt(d.excluded_samples,0)+' ('+fmt(d.excluded_percent,1)+'%)';
 $('learnLightContacts').textContent=fmt(d.light_contact_samples,0);
 $('learnHardImpacts').textContent=fmt(d.hard_impact_samples,0);
 $('learnRecovery').textContent=fmt(d.impact_recovery_samples,0);
 $('learnQualified').textContent=fmt(d.qualified_episodes,0);
 $('learnShort').textContent=fmt(d.short_episodes_excluded,0);
 $('learningDiagnosticStatus').textContent='Diagnóstico consultado manualmente. Estos contadores describen la captura y clasificación, no la confianza de predicción.';
}
async function loadLearningCoverage(){
 const coverageStatus=$('learningCoverageStatus');
 const profileStatus=$('responseProfileStatus');
 coverageStatus.textContent='Consultando cobertura de valores observados…';
 profileStatus.textContent='Consultando perfiles de respuesta…';
 const current=data.current;
 const params=new URLSearchParams();
 if(current?.detected){params.set('vehicle_key',current.vehicle_key);params.set('build_hash',current.build_hash||'');params.set('profile',current.profile||'');}
 const query=params.toString();
 // Query sequentially: both endpoints share the service's SQLite connection.
 // Concurrent reads can contend with live telemetry writes on slower PCs.
 try{
  const coverage=await get('/api/learning/coverage'+(query?'?'+query:''));
  data.learningCoverage=coverage;
  renderLearning();
 }catch(error){
  coverageStatus.textContent='No se pudo consultar la cobertura: '+String(error);
 }
 try{
  const profiles=await get('/api/learning/profiles'+(query?'?'+query:''));
  data.responseProfiles=profiles;
  renderResponseProfiles();
 }catch(error){
  profileStatus.textContent='No se pudieron consultar los perfiles: '+String(error);
 }
}
function renderResponseProfiles(){
 const d=data.responseProfiles,host=$('responseProfileRows');
 if(!d){$('responseProfileStatus').textContent='Los perfiles todavía no se consultaron.';return}
 if(!d.available){$('responseProfileStatus').textContent=d.reason||'No hay muestras disponibles para construir perfiles.';host.innerHTML='<tr><td colspan="18" class="empty">Sin perfiles de respuesta.</td></tr>';$('responseProfileMeta').innerHTML='';$('responseRecommendationRows').innerHTML='<div class="empty">No hay combinaciones para recomendar.</div>';return}
 const bands=d.speed_bands_kmh||{};
 $('responseProfileStatus').textContent=fmt(d.eligible_samples,0)+' muestras incluidas · '+fmt(d.configurations,0)+' configuraciones · '+fmt(d.profiles_total,0)+' perfiles'+(d.truncated?' · consulta limitada':'')+'. '+(d.speed_band_method||'');
 $('responseProfileMeta').innerHTML=[
  ['Vehículo',d.vehicle_model||d.vehicle_key],
  ['Masa (feed)',d.vehicle_mass_feed==null?'No disponible':fmt(d.vehicle_mass_feed,2)],
  ['Muestras incluidas',fmt(d.eligible_samples,0)],
  ['Configuraciones',fmt(d.configurations,0)],
  ['Perfiles situación/velocidad',fmt(d.profiles_total,0)],
  ['Límites baja/media',bands.low_max==null?'—':fmt(bands.low_max,1)+' km/h'],
  ['Límite media/alta',bands.medium_max==null?'—':fmt(bands.medium_max,1)+' km/h']
 ].map(([k,v])=>'<div><label>'+esc(k)+'</label><strong>'+esc(v)+'</strong></div>').join('');
 const situationNames={acceleration:'Aceleración',braking:'Frenada',braking_turn:'Frenada en giro',accelerating_turn:'Aceleración en giro',turning:'Giro',drift:'Derrape',countersteer:'Contravolante',handbrake:'Freno de mano',cruise:'Crucero',low_speed:'Baja velocidad',airborne:'En el aire',partial_contact:'Contacto parcial'};
 const bandNames={low:'Baja',medium:'Media',high:'Alta',unknown:'Sin velocidad'};
 const m=(p,key,digits=2)=>{const x=p.metrics?.[key];return x?.mean==null?'—':'<span title="Mediana '+fmt(x.median,digits)+' · dispersión '+fmt(x.stddev,digits)+' · '+fmt(x.count,0)+' lecturas">'+fmt(x.mean,digits)+'</span>'};
 const rows=(d.profiles||[]).slice(0,500);
 host.innerHTML=rows.length?rows.map(p=>{
  const sliders=flattenSliders(p.sliders||{}).map(([k,v])=>friendlyLabel(k)+': '+fmt(v,2)).join(' · ');
  const pair=(a,b)=>m(p,a)+' / '+m(p,b);
  return '<tr><td><b>Config #'+fmt(p.config_id,0)+'</b><small class="subline">'+esc(situationNames[p.situation]||p.situation)+' · '+esc(String(p.build_hash||'').slice(0,8))+' · '+esc(p.profile||'—')+'</small><details><summary>Ver reglajes</summary><small>'+esc(sliders||'Sin sliders registrados')+'</small></details></td><td>'+esc(bandNames[p.speed_band]||p.speed_band)+'</td><td>'+fmt(p.sample_count,0)+'<small class="subline">'+fmt(p.episode_count,0)+' episodios identificados</small></td><td>'+m(p,'speed_avg_kmh')+'</td><td>'+m(p,'positive_accel_g')+'</td><td>'+m(p,'yaw_rate_abs_dps')+'</td><td>'+m(p,'yaw_response_dps_per_deg')+'</td><td>'+m(p,'lateral_g_per_steer_deg')+'</td><td>'+m(p,'lateral_g_abs')+'</td><td>'+m(p,'slip_angle_abs_deg')+'</td><td>'+pair('front_slip_lat_abs','rear_slip_lat_abs')+'</td><td>'+pair('front_slip_long_abs','rear_slip_long_abs')+'</td><td>'+pair('front_grip_feed','rear_grip_feed')+'</td><td>'+pair('front_suspension_feed','rear_suspension_feed')+'</td><td>'+m(p,'roll_rate_abs_dps')+'</td><td>'+m(p,'pitch_rate_abs_dps')+'</td><td>'+m(p,'braking_decel_g')+'</td><td>'+m(p,'ground_contact_wheels')+'</td></tr>';
 }).join(''):'<tr><td colspan="18" class="empty">No hay perfiles que mostrar.</td></tr>';
 const recs=(d.recommendations||[]).slice(0,12);
 $('responseRecommendationRows').innerHTML=recs.length?recs.map(r=>{
  const values=flattenSliders(r.candidate_config?.sliders||{}).map(([k,v])=>friendlyLabel(k)+': '+fmt(v,2)).join(' · ');
  return '<div class="compact-row"><div><b>'+esc(friendlyLabel(r.parameter))+' = '+fmt(r.value,3)+'</b><small>'+fmt(r.sample_count,0)+' muestras para este valor · '+fmt(r.configuration_count,0)+' configuraciones · configuración candidata #'+fmt(r.candidate_config?.config_id||0,0)+' ('+fmt(r.candidate_sample_count,0)+' muestras)</small><small>'+esc(values)+'</small></div><span class="tag">Explorar</span></div>';
 }).join(''):'<div class="empty">Los valores registrados tienen una cobertura similar o todavía no hay suficientes datos para recomendar una combinación.</div>';
}
async function loadLearningDiagnostics(){
 const button=$('runLearningDiagnostics');button.disabled=true;$('learningDiagnosticStatus').textContent='Consultando contadores de diagnóstico…';
 try{data.learningDiagnostics=await get('/api/learning/diagnostics');renderLearningDiagnostics(data.learningDiagnostics);}
 catch(error){$('learningDiagnosticStatus').textContent='No se pudo consultar el diagnóstico: '+String(error);}
 finally{button.disabled=false;}
}
function renderInteractions(){
 const d=data.interactions;
 if(!d){$('interactionStatus').textContent='Todavía no se consultó el análisis.';$('interactionRows').innerHTML='<tr><td colspan="8" class="empty">Presioná Actualizar análisis para consultar la base local.</td></tr>';$('interactionWindows').innerHTML='';return}
 const vehicles=d.vehicles||[],select=$('interactionVehicleSelect');
 select.innerHTML=vehicles.map(v=>'<option value="'+esc(v.vehicle_key)+'">'+esc(v.display_name||v.model)+' · '+fmt(v.sample_count,0)+' muestras</option>').join('')||'<option value="">Sin vehículos</option>';
 select.value=d.selected_vehicle_key||interactionVehicleKey||'';
 if(!d.available){$('interactionStatus').textContent=d.reason||'Sin datos suficientes.';$('interactionRows').innerHTML='<tr><td colspan="8" class="empty">No hay interacciones para este vehículo.</td></tr>';$('interactionWindows').innerHTML='';$('interactionMeta').innerHTML='';$('interactionWarning').textContent=d.reason||'';return}
 const s=d.summary;
 $('interactionStatus').textContent=`${d.vehicle} · ${fmt(d.analyzed_sample_count,0)} muestras consultadas · ${fmt(d.scope_count,0)} paquetes/reglajes`;
 $('interactionMeta').innerHTML=`<div><label>Grupos de contexto</label><strong>${fmt(s.group_count,0)}</strong></div><div><label>Episodios independientes</label><strong>${fmt(d.episode_count,0)}</strong></div><div><label>Ventanas temporales</label><strong>${fmt(d.window_count,0)}</strong></div><div><label>Respuestas 0–10 s</label><strong>${fmt(d.analysis_layers?.instantaneous??0,0)}</strong></div><div><label>Prolongadas >10 s</label><strong>${fmt(d.analysis_layers?.prolonged??0,0)}</strong></div><div><label>Muestras consultadas</label><strong>${fmt(d.analyzed_sample_count,0)}${d.truncated?' · límite aplicado':''}</strong></div>`;
 const groups=[...s.groups].sort((x,y)=>y.sample_count-x.sample_count).slice(0,60);
 $('interactionRows').innerHTML=groups.length?groups.map(g=>`<tr><td><b>${esc(g.config_hash)}</b><small class="subline">Reglaje Dyno: ${esc(g.profile||'no identificado')} · ${esc(g.build_hash||'paquete desconocido')}</small></td><td>${esc(g.speed_band)}<small class="subline">${fmt(g.micro_min_kmh,1)}–${fmt(g.micro_max_kmh,1)} km/h · media ${fmt(g.avg_speed_kmh,1)}</small><small class="subline">Menos de 3,5 km/h: ${fmt(g.below_3_5_kmh_sample_count,0)} muestras</small></td><td>${esc(g.control_signature)}</td><td>${esc(g.surface)} · ${esc(g.input_device)}</td><td>${fmt(g.sample_count,0)}<small class="subline">${fmt(g.independent_episode_count,0)} episodios</small></td><td>${fmt(g.avg_abs_yaw_rate_dps)} °/s</td><td>${fmt(g.avg_abs_slip_angle_deg)}°</td><td>${g.contains_high_slip_or_yaw?'Sí · conservado':'No'}</td></tr>`).join(''):'<tr><td colspan="8" class="empty">No se encontraron grupos.</td></tr>';
 const wins=(d.windows||[]).slice(-40).reverse();
 $('interactionWindows').innerHTML=wins.length?wins.map(w=>`<div class="compact-row"><div><b>${esc(w.control_signature)}</b><small>${esc(w.analysis_layer_label||'Ventana temporal')} · Episodio #${esc(w.episode_id??'—')} · ${fmt(w.start_speed_kmh)}→${fmt(w.end_speed_kmh)} km/h · ${fmt(w.duration_s,2)} s · ${fmt(w.sample_count,0)} muestras · ${w.steering_direction_reversals} reversión(es) de dirección${w.is_fragment?' · fragmento corto':''}<br>${esc(w.control_signature_start||'—')} → ${esc(w.control_signature_end||'—')} · Reglaje Dyno: ${esc(w.profile||'no identificado')}</small></div><strong>Δ slip ${w.slip_delta_deg>=0?'+':''}${fmt(w.slip_delta_deg)}°</strong></div>`).join(''):'<div class="empty">Todavía no hay ventanas temporales suficientes.</div>';
 $('interactionWarning').textContent=d.warning;
}
async function loadInteractions(){ $('interactionStatus').textContent='Analizando registros locales…';try{const query=interactionVehicleKey?'?vehicle_key='+encodeURIComponent(interactionVehicleKey):'';data.interactions=await get('/api/interactions'+query);interactionVehicleKey=data.interactions.selected_vehicle_key||interactionVehicleKey;renderInteractions()}catch(e){$('interactionStatus').textContent='No se pudo consultar el análisis: '+String(e)}}
async function loadMaps(){const host=$('mapCards');host.innerHTML='<div class="empty">Reconstruyendo mapas y superficies observadas…</div>';try{data.maps=await get('/api/maps');data.mapsLoaded=true;renderMaps()}catch(error){host.innerHTML='<div class="empty">No se pudieron cargar los mapas: '+esc(error)+'</div>'}}
function renderMaps(){
 $('mapCards').innerHTML=data.maps.length?data.maps.map(m=>{
  const areas=(m.area_list||[]).map(esc).join(' · ')||'Zona no informada';
  return `<article class="map-card"><span class="eyebrow">MAPA / TRAZADO</span><h3>${esc(m.map)}</h3><p>${esc(m.track_name||'Pista sin nombre en el feed')} · track ${esc(m.track)}</p><div class="map-preview-wrap">${routeSvg(m.terrain_cells)}<button class="secondary map-expand" type="button" data-map-expand aria-expanded="false">Ampliar mapa</button></div><div class="map-stats"><span><b>${fmt(m.episodes,0)}</b> episodios</span><span><b>${fmt(m.sessions,0)}</b> sesiones</span>${m.route_length_m?`<span><b>${fmt(m.route_length_m/1000,2)}</b> km</span>`:''}</div><small><b>Zonas:</b> ${areas} · ${fmt(m.spatial_samples||0,0)} muestras espaciales</small><small><b>Traza:</b> ${esc(m.trace_source||'Trazado declarado por el juego')} · ${fmt(m.observed_trace_samples||0,0)} posiciones XYZ observadas</small><small><b>Superficies:</b> ${fmt(m.terrain_cell_count||0,0)} celdas · ${fmt(m.terrain_wheel_observations||0,0)} lecturas de ruedas</small><div class="terrain-legend">${Object.entries(m.terrain_surface_legend||{}).map(([k,v])=>'<span><i style="background:'+surfaceColor(k)+'"></i>'+esc(k)+' '+fmt(v,0)+'</span>').join('')}</div><small>La intensidad tenue usa la altura Z observada del vehículo como aproximación; no mide directamente la altura del suelo.</small><small>${m.sector_fractions?.length?`${m.sector_fractions.length} fracciones de sector · `:''}${m.route_reverse?'Sentido inverso · ':''}${m.race_kinds?`Modos: ${esc(m.race_kinds)} · `:''}Última actividad: ${date(m.last_seen)}</small></article>`
 }).join(''):'<div class="empty">Todavía no hay datos suficientes para identificar mapas o zonas.</div>';
}
function renderHistory(){const sliderSummary=s=>Object.entries(s||{}).map(([k,v])=>`${label(k)}: ${Array.isArray(v)?'['+v.map(x=>fmt(x,2)).join(', ')+']':fmt(v,2)}`).join(' · ');const configSummary=c=>[sliderSummary(c.sliders),Object.entries(c.stance||{}).map(([k,v])=>`Stance ${k}: ${fmt(v,3)}`).join(' · ')].filter(Boolean).join(' | ');$('configRows').innerHTML=data.configs.length?data.configs.map(c=>`<tr><td><b>${esc(c.display_name||c.model)}</b><small class="subline">${esc(c.vehicle_key)}</small></td><td><span class="tag">${esc(c.profile)}</span></td><td>${date(c.last_seen)}</td><td class="wrap-cell">${esc(configSummary(c))}</td></tr>`).join(''):'<tr><td colspan="4" class="empty">Todavía no hay configuraciones.</td></tr>';
 $('changeRows').innerHTML=data.changes.length?data.changes.map(c=>`<tr><td>${date(c.changed_at)}</td><td>${esc(c.model)}</td><td>${esc(c.new_profile||'—')}</td><td>${(c.changed_keys||[]).map(k=>`<span class="tag">${esc(k)}</span>`).join('')||'Cambio de configuración'}</td></tr>`).join(''):'<tr><td colspan="4" class="empty">Todavía no se detectaron cambios.</td></tr>';
 $('sessionRows').innerHTML=data.sessions.length?data.sessions.map(s=>`<tr><td>${date(s.started_at)}</td><td>${esc(s.display_name||s.model)}</td><td>${esc(s.map||'—')} / ${esc(s.area||'—')}</td><td>${esc(s.profile||'—')}</td><td>${fmt(s.sample_count,0)}</td><td><span class="tag">${esc(s.status)}</span></td></tr>`).join(''):'<tr><td colspan="6" class="empty">Todavía no hay sesiones.</td></tr>'}

let runState={detail:null,playing:false,started:0,elapsed:0,timer:null};
let runSearchActive=false;
async function searchRuns(useFilters=true){
 const params=new URLSearchParams();
 if(useFilters){
  const q=$('runSearchText').value.trim(),min=$('runMinDuration').value,from=$('runFromDate').value,to=$('runToDate').value;
  if(q)params.set('q',q);if(min!==''&&min!=='30')params.set('min_duration',min);
  if(from)params.set('from',String(Date.parse(from+'T00:00:00')/1000));
  if(to)params.set('to',String(Date.parse(to+'T00:00:00')/1000+86400));
 }
 try{data.runs=await get('/api/runs'+(params.size?'?'+params.toString():''));runSearchActive=useFilters&&params.size>0;renderRuns();}
 catch(error){$('runResultNote').textContent='No se pudo consultar el historial: '+String(error);}
}
function renderRuns(){
 const rows=data.runs||[];
 $('runCount').textContent=`${rows.length} recorridos${runSearchActive?' encontrados':' recientes'}`;
 $('runRows').innerHTML=rows.length?rows.map(r=>`<tr><td>${date(r.started_at)}</td><td>${esc(r.vehicle_name||r.vehicle_model)}</td><td>${esc(r.map||'—')} / ${esc(r.area||'—')}<small class="subline">${esc(r.track_name||('track '+(r.track??'—')))}</small></td><td>${duration(r.duration_s)}</td><td>${fmt(r.sample_count,0)}</td><td>${fmt(r.config_count,0)} configuración(es)</td><td>${fmt(r.spatial_samples,0)} muestras</td><td><button class="secondary" data-run="${r.id}">Reproducir</button></td></tr>`).join(''):'<tr><td colspan="8" class="empty">No hay recorridos que coincidan. Probá ampliar la duración o el período de búsqueda.</td></tr>';
 $('runResultNote').textContent=runSearchActive?`Resultados de búsqueda: ${rows.length}. Se muestran hasta 100 coincidencias; los datos originales permanecen intactos.`:'Mostrando los cinco recorridos recientes de más de 30 segundos.';
 $('runRows').querySelectorAll('[data-run]').forEach(b=>b.addEventListener('click',()=>loadRun(Number(b.dataset.run))));
}
function stopRunTimer(){if(runState.timer){clearInterval(runState.timer);runState.timer=null}runState.playing=false;$('runPlay').textContent='Reproducir'}
function spatialTrajectorySvg(samples,currentIndex,currentPosition,currentForward,currentVelocity){
 const valid=samples.map((s,i)=>({s,i,p:s.position_m})).filter(x=>Array.isArray(x.p)&&x.p.length===3&&x.p.every(v=>Number.isFinite(Number(v))));
 if(valid.length<2)return '';
 const xs=valid.map(x=>Number(x.p[0])),ys=valid.map(x=>Number(x.p[1]));
 const minX=Math.min(...xs),maxX=Math.max(...xs),minY=Math.min(...ys),maxY=Math.max(...ys);
 const dx=maxX-minX,dy=maxY-minY,scale=Math.min(900/(dx||1),420/(dy||1));
 const ox=(1000-dx*scale)/2,oy=(500-dy*scale)/2;
 const xy=p=>[ox+(Number(p[0])-minX)*scale,500-(oy+(Number(p[1])-minY)*scale)];
 const path=valid.map(x=>{const q=xy(x.p);return q.map(v=>v.toFixed(2)).join(',')}).join(' ');
 const fallback=valid.reduce((best,x)=>Math.abs(x.i-currentIndex)<Math.abs(best.i-currentIndex)?x:best,valid[0]);
 const position=Array.isArray(currentPosition)&&currentPosition.length===3?currentPosition:fallback.p;
 const q=xy(position),f=currentForward||fallback.s.forward,v=currentVelocity||fallback.s.velocity_mps;
 let arrows='';
 if(Array.isArray(f)&&f.length===3&&f.every(n=>Number.isFinite(Number(n)))){
  const fx=Number(f[0]),fy=Number(f[1]),n=Math.hypot(fx,fy);
  if(n>.01){const ex=q[0]+fx/n*27,ey=q[1]-fy/n*27;arrows+=`<line x1="${q[0]}" y1="${q[1]}" x2="${ex}" y2="${ey}" stroke="#fbbf24" stroke-width="4" stroke-linecap="round"/>`;}
 }
 if(Array.isArray(v)&&v.length===3&&v.every(n=>Number.isFinite(Number(n)))){
  const vx=Number(v[0]),vy=Number(v[1]),n=Math.hypot(vx,vy);
  if(n>.2){const ex=q[0]+vx/n*38,ey=q[1]-vy/n*38;arrows+=`<line x1="${q[0]}" y1="${q[1]}" x2="${ex}" y2="${ey}" stroke="#34d399" stroke-width="3" stroke-linecap="round" stroke-dasharray="5 3"/>`;}
 }
 const impacts=valid.filter(x=>x.s.impact&&Array.isArray(x.p)&&x.p.length===3).map(x=>{const p=xy(x.p);return `<g class="impact-marker"><circle cx="${p[0]}" cy="${p[1]}" r="13" fill="#ef4444" fill-opacity=".16"/><path d="M ${p[0]-7} ${p[1]-7} L ${p[0]+7} ${p[1]+7} M ${p[0]+7} ${p[1]-7} L ${p[0]-7} ${p[1]+7}" stroke="#ff4d5e" stroke-width="4.5" stroke-linecap="round"/><title>Choque detectado · ${fmt(x.s.speed_kmh,1)} km/h · ${date(x.s.recorded_at)}</title></g>`}).join("");
 return `<svg class="spatial-trajectory" viewBox="0 0 1000 500" role="img" aria-label="Trayectoria espacial real en coordenadas XY con marcas de impacto"><polyline points="${path}" fill="none" stroke="#43c5ff" stroke-width="3" stroke-linecap="round" stroke-linejoin="round" vector-effect="non-scaling-stroke"/>${impacts}<circle cx="${q[0]}" cy="${q[1]}" r="8" fill="#fbbf24" stroke="#111827" stroke-width="3"/>${arrows}<text x="18" y="28" fill="#94a3b8" font-size="17">Plano XY · metros · ${valid.length} posiciones</text><text x="18" y="54" fill="#fbbf24" font-size="15">— Orientación</text><text x="165" y="54" fill="#34d399" font-size="15">- - Movimiento</text><text x="340" y="54" fill="#ff6b78" font-size="15">✕ Choque</text></svg>`;
}
function renderRunFrame(){
 const d=runState.detail;if(!d)return;
 const a=d.samples||[];if(!a.length)return;
 const total=Math.max(0,(Number(a[a.length-1].recorded_at)-Number(a[0].recorded_at)));
 const t=Math.max(0,Math.min(total,runState.elapsed));
 const targetTime=Number(a[0].recorded_at)+t;
 let idx=0;while(idx<a.length-1 && Number(a[idx+1].recorded_at)<=targetTime)idx++;
 const left=a[idx],right=a[Math.min(idx+1,a.length-1)];
 const t0=Number(left.recorded_at),t1=Number(right.recorded_at);
 const fraction=t1>t0?Math.max(0,Math.min(1,(targetTime-t0)/(t1-t0))):0;
 const lerp=(x,y)=>Number.isFinite(Number(x))&&Number.isFinite(Number(y))?Number(x)+(Number(y)-Number(x))*fraction:(x??y);
 const lerpVec=(x,y)=>Array.isArray(x)&&x.length===3&&Array.isArray(y)&&y.length===3&&x.every(Number.isFinite)&&y.every(Number.isFinite)?x.map((v,i)=>v+(y[i]-v)*fraction):(Array.isArray(x)?x:Array.isArray(y)?y:null);
 const normalizeVec=v=>Array.isArray(v)&&v.length===3?(Math.hypot(...v)>1e-9?v.map(n=>n/Math.hypot(...v)):v):null;
 const s={...left};
 for(const key of ['speed_kmh','yaw_rate_dps','slip_angle_deg','lat_g'])s[key]=lerp(left[key],right[key]);
 s.position_m=lerpVec(left.position_m,right.position_m);
 s.velocity_mps=lerpVec(left.velocity_mps,right.velocity_mps);
 s.forward=normalizeVec(lerpVec(left.forward,right.forward));
 const maxSpeed=Math.max(1,...a.map(x=>Number(x.speed_kmh)||0));
 const x=total>0?t/total*1000:0;
 const px=total>0? a.map((v,i)=>`${(Number(v.recorded_at)-Number(a[0].recorded_at))/total*1000},${90-(Number(v.speed_kmh)||0)/maxSpeed*76}`).join(' '):'0,90 1000,90';
 const spatialCount=a.filter(v=>Array.isArray(v.position_m)&&v.position_m.length===3).length;
 const spatial=Array.isArray(s.position_m)?s.position_m:null;
 const vector=Array.isArray(s.velocity_mps)?s.velocity_mps:null;
 const spatialSpeed=vector?Math.hypot(...vector)*3.6:null;
 const path=spatialTrajectorySvg(a,idx,spatial,s.forward,vector);
 const screen=$('runScreen');
 screen.innerHTML=`${path||'<div class="notice warning">Este recorrido no contiene suficientes posiciones XYZ válidas para dibujar una trayectoria.</div>'}<div class="run-live"><div><span>VELOCIDAD</span><strong>${fmt(s.speed_kmh,1)} <small>km/h</small></strong></div><div><span>YAW</span><strong>${fmt(s.yaw_rate_dps,1)} <small>°/s</small></strong></div><div><span>SLIP</span><strong>${fmt(s.slip_angle_deg,1)} <small>°</small></strong></div><div><span>G LATERAL</span><strong>${fmt(s.lat_g,2)} <small>G</small></strong></div></div>
 <svg class="run-chart" viewBox="0 0 1000 110" preserveAspectRatio="none" role="img" aria-label="Velocidad registrada durante el recorrido"><polyline points="${px}" fill="none" stroke="#4bb9f2" stroke-width="2.4" vector-effect="non-scaling-stroke"/><line x1="${x}" x2="${x}" y1="5" y2="98" stroke="#fbbf24" stroke-width="2" vector-effect="non-scaling-stroke"/><text x="8" y="12" fill="#94a3b8" font-size="10">0–${fmt(maxSpeed,0)} km/h</text></svg>
 <div class="run-current"><span>MUESTRA ${idx+1} / ${a.length}</span><b>${esc(s.quality_reason||'—')}</b><span>${esc(s.profile||'perfil no identificado')} · ${esc(s.config_hash||'').slice(0,8)}</span></div>`;
 $('runSeek').value=total>0?String(Math.round(t/total*1000)):'0';
 $('runClock').textContent=`${t.toFixed(1)} / ${total.toFixed(1)} s`;
 $('runMetrics').innerHTML=`<div><span>Velocidad feed</span><b>${fmt(s.speed_kmh,1)} km/h</b></div><div><span>Velocidad vectorial</span><b>${fmt(spatialSpeed,1)} km/h</b></div><div><span>Posición mundial XYZ</span><b>${spatial?spatial.map(v=>fmt(v,2)).join(' / ')+' m':'—'}</b></div><div><span>Posiciones del recorrido</span><b>${fmt(spatialCount,0)} / ${fmt(a.length,0)}</b></div>`;
 if(t>=total)stopRunTimer();
}
async function loadRun(id){
 try{
  stopRunTimer();const d=await get(`/api/run?id=${encodeURIComponent(id)}`);runState.detail=d;runState.elapsed=0;
  const r=d.run,a=d.samples||[],keys=[...new Set(a.flatMap(x=>x.spatial_keys||[]))];
  $('runTitle').textContent=`Recorrido #${r.id} · ${r.vehicle_name||r.vehicle_model}`;
  $('runSubtitle').textContent=`${r.map||'Mapa desconocido'} · ${r.area||'zona desconocida'} · ${duration(r.duration_s)} · ${a.length} muestras`;
  $('runStatus').textContent=r.status==='recording'?'EN CAPTURA':'REGISTRADO';
  $('runPlay').disabled=!a.length;$('runReset').disabled=!a.length;$('runSeek').disabled=!a.length;
  const spatialSample=a.find(x=>Object.keys(x.spatial||{}).length);
  const probe=d.feed_probe_summary||[];
  const likely=probe.filter(x=>/position|location|coord|world|transform|matrix|translation|origin|(^|[._])(x|y|z)([._]|$)/i.test(x.path));
  const rows=probe.slice(0,45).map(x=>`<tr><td><code>${esc(x.path)}</code></td><td>${esc((x.types||[]).join(', '))}</td><td>${fmt(x.count,0)} muestras</td><td>${esc((x.examples||[]).map(v=>JSON.stringify(v)).join(' · '))}</td></tr>`).join('');
  $('runSpatialNote').innerHTML=`<b>Diagnóstico automático del feed</b><p>Se inspeccionaron ${fmt(probe.length,0)} campos distintos a lo largo de ${fmt(a.length,0)} muestras, sin que tengas que revisar el CSV.</p><p><b>Candidatos espaciales:</b> ${likely.length?likely.map(x=>esc(x.path)).join(', '):'todavía no hay campos con nombres espaciales reconocibles'}.</p><p>${fmt(a.filter(x=>Object.keys(x.spatial||{}).length).length,0)} muestras contienen objetos espaciales reconocidos por nombre. Esto no confirma aún que sean coordenadas del vehículo.</p><details><summary>Ver resumen de campos detectados (${probe.length})</summary><div class="table-wrap"><table><thead><tr><th>Campo</th><th>Tipo</th><th>Presencia</th><th>Ejemplos</th></tr></thead><tbody>${rows||'<tr><td colspan="4">No se detectaron campos numéricos.</td></tr>'}</tbody></table></div></details>${spatialSample?`<details><summary>Ver objeto espacial original</summary><pre>${esc(JSON.stringify(spatialSample.spatial,null,2))}</pre></details>`:''}`;
  const list=$('runsListPanel'),player=$('runPlayerPanel');
  list.classList.add('runs-list-leaving');player.hidden=false;player.classList.remove('run-player-opening');void player.offsetWidth;player.classList.add('run-player-opening');
  window.setTimeout(()=>{list.hidden=true;list.classList.remove('runs-list-leaving');},360);
  renderRunFrame();
 }catch(e){toast('No se pudo cargar ese recorrido.');console.error(e)}
}
function toggleRunPlayback(){
 if(!runState.detail)return;
 const a=runState.detail.samples||[];if(!a.length)return;
 const total=Math.max(0,Number(a[a.length-1].recorded_at)-Number(a[0].recorded_at));
 if(runState.playing){stopRunTimer();return}
 if(runState.elapsed>=total)runState.elapsed=0;
 runState.playing=true;runState.started=performance.now()-runState.elapsed*1000;$('runPlay').textContent='Pausar';
 runState.timer=setInterval(()=>{runState.elapsed=(performance.now()-runState.started)/1000;renderRunFrame()},16);
}

async function refresh(){try{const previousCurrent=data.current;const [health,summary,configs,episodes,sessions,changes,current]=await Promise.all([get('/api/health'),get('/api/summary'),get('/api/configs'),get('/api/episodes'),get('/api/sessions'),get('/api/changes'),get('/api/current')]);Object.assign(data,{summary,configs,episodes,sessions,changes,current});const learningIdentity=c=>c?.detected?[c.vehicle_key,c.build_hash,c.profile].join('|'):'';if(learningIdentity(previousCurrent)!==learningIdentity(current)){data.learningCoverage=null;selectedLearningParam=null;data.interactions=null;interactionVehicleKey=null;if($('tab-learning').classList.contains('active'))loadLearningCoverage()}$('appVersion').textContent=`v${health.version}`;$('appVersionFooter').textContent=`v${health.version}`;if((current?.config_id??null)!==benchConfigId||(current?.baseline?.id??null)!==benchBaselineId){benchConfigId=current?.config_id??null;benchBaselineId=current?.baseline?.id??null;proposed={};selectedParam=null;renderBench()}$('status').textContent='Servicio local conectado';$('status').className='pill online';$('vehicleName').textContent=current.detected?(current.display_name||current.model):'Esperando vehículo';$('vehicleProfile').textContent=current.detected?current.profile:'—';renderOverview();renderCurrent();populateFilters();renderEpisodes();renderHistory();renderLearning();}catch(e){$('status').textContent='Servicio desconectado';$('status').className='pill offline';console.error(e)}}
let navigationTransitionTimer=null;
function switchTab(tab){
 const home=$('homeLauncher'),main=$('appMain');
 const isHome=!tab||tab==='home';
 if(navigationTransitionTimer)window.clearTimeout(navigationTransitionTimer);
 document.querySelectorAll('.view').forEach(v=>v.classList.toggle('active',!isHome&&v.id===`tab-${tab}`));
 if(isHome){
  if(!main.hidden){
   main.classList.remove('app-main-leaving');void main.offsetWidth;main.classList.add('app-main-leaving');
   home.hidden=false;home.classList.remove('launcher-entering');void home.offsetWidth;home.classList.add('launcher-entering');
   navigationTransitionTimer=window.setTimeout(()=>{main.hidden=true;main.classList.remove('app-main-leaving');home.classList.remove('launcher-entering');},340);
  }
  stopRunTimer();$('runPlayerPanel').hidden=true;$('runsListPanel').hidden=false;
 }else{
  if(!home.hidden){
   home.classList.remove('launcher-leaving');void home.offsetWidth;home.classList.add('launcher-leaving');
   main.hidden=false;main.classList.remove('app-main-entering');void main.offsetWidth;main.classList.add('app-main-entering');
   navigationTransitionTimer=window.setTimeout(()=>{home.hidden=true;home.classList.remove('launcher-leaving');main.classList.remove('app-main-entering');},340);
  }else{home.hidden=true;main.hidden=false;}
 }
}
async function loadLauncherIcons(){
 const files={overview:'icon-overview.svg',episodes:'icon-episodes.svg',runs:'icon-runs.svg',learning:'icon-learning.svg',current:'icon-current.svg',bench:'icon-bench.svg',maps:'icon-maps.svg',history:'icon-history.svg'};
 await Promise.all(Object.entries(files).map(async([section,file])=>{
  const card=document.querySelector(`[data-open-section="${section}"]`);if(!card)return;
  const response=await fetch('/assets/'+file,{cache:'no-cache'});if(!response.ok)throw new Error('No se pudo cargar '+file);
  const markup=await response.text();const parsed=new DOMParser().parseFromString(markup,'image/svg+xml');
  const svg=parsed.documentElement;if(svg.nodeName.toLowerCase()!=='svg'||parsed.querySelector('parsererror'))throw new Error('SVG inválido: '+file);
  const old=card.querySelector('svg');if(old)old.replaceWith(document.importNode(svg,true));
 }));
}
function renderPairingCode(data){const result=$('pairingResult');result.hidden=false;result.innerHTML=`<b>Código temporal (válido por ${fmt(data.expires_in,0)} s)</b><p><code>${esc(data.code)}</code></p><p>Pegalo en el popup de la extensión. No compartas este código; al usarlo se invalida.</p><button id="regeneratePairing" class="secondary">Generar otro código</button>`;$('regeneratePairing').addEventListener('click',async()=>{try{const response=await fetch('/api/pairing/regenerate',{method:'POST',cache:'no-store'});const body=await response.json();if(!response.ok)throw new Error(body.error||`HTTP ${response.status}`);renderPairingCode(body);}catch(error){result.textContent=`No se pudo regenerar: ${String(error)}`;}});}
$('mapCards').addEventListener('click',event=>{const button=event.target.closest('[data-map-expand]');if(!button)return;const card=button.closest('.map-card');if(!card)return;const expanded=card.classList.toggle('expanded');button.textContent=expanded?'Reducir mapa':'Ampliar mapa';button.setAttribute('aria-expanded',String(expanded));});
function openSection(tab){switchTab(tab);if(tab==='learning'&&!data.learningCoverage)loadLearningCoverage();if(tab==='maps')loadMaps();if(tab==='interactions'&&!data.interactions)loadInteractions();}
document.querySelectorAll('[data-open-section]').forEach(b=>b.addEventListener('click',()=>openSection(b.dataset.openSection)));
document.querySelectorAll('[data-go]').forEach(b=>b.addEventListener('click',()=>openSection(b.dataset.go)));
document.querySelectorAll('.view').forEach(view=>{const back=document.createElement('button');back.type='button';back.className='view-back secondary';back.textContent='← Inicio';back.addEventListener('click',()=>switchTab('home'));view.insertBefore(back,view.firstChild);});['filterActivity','filterMap','filterArea','filterVehicle'].forEach(id=>$(id).addEventListener('change',renderEpisodes));$('refresh').addEventListener('click',refresh);$('refreshMaps').addEventListener('click',loadMaps);$('refreshInteractions').addEventListener('click',loadInteractions);$('refreshLearningCoverage').addEventListener('click',loadLearningCoverage);$('runLearningDiagnostics').addEventListener('click',loadLearningDiagnostics);$('interactionVehicleSelect').addEventListener('change',()=>{interactionVehicleKey=$('interactionVehicleSelect').value||null;data.interactions=null;loadInteractions()});$('runPlay').addEventListener('click',toggleRunPlayback);$('runReset').addEventListener('click',()=>{stopRunTimer();runState.elapsed=0;renderRunFrame()});$('searchRuns').addEventListener('click',()=>searchRuns(true));$('resetRunSearch').addEventListener('click',()=>{$('runSearchText').value='';$('runMinDuration').value='30';$('runFromDate').value='';$('runToDate').value='';searchRuns(false)});$('runSearchText').addEventListener('keydown',event=>{if(event.key==='Enter')searchRuns(true)});$('closeRunPlayer').addEventListener('click',()=>{stopRunTimer();const player=$('runPlayerPanel'),list=$('runsListPanel');player.classList.add('run-player-leaving');window.setTimeout(()=>{player.classList.remove('run-player-opening','run-player-leaving');player.hidden=true;list.hidden=false;list.classList.remove('runs-list-leaving');},280);});$('runSeek').addEventListener('input',()=>{if(!runState.detail)return;stopRunTimer();const a=runState.detail.samples||[];const total=a.length?Number(a[a.length-1].recorded_at)-Number(a[0].recorded_at):0;runState.elapsed=total*Number($('runSeek').value)/1000;renderRunFrame()});$('loadCurrentBench').addEventListener('click',()=>{proposed={};for(const [k,v] of flattenSliders(actualSliders()))if(groupForKey(k)!=='hidden')proposed[k]=Number(v);renderBench();toast('Propuesta cargada desde los reglajes actuales.')});$('resetBench').addEventListener('click',()=>{proposed={};for(const [k,v] of flattenSliders(data.current?.baseline?.sliders))if(groupForKey(k)!=='hidden')proposed[k]=Number(v);renderBench();toast('Propuesta cargada desde el Default.')});$('backup').addEventListener('click',async()=>{try{const r=await fetch('/api/backup',{method:'POST',cache:'no-store'});if(!r.ok)throw new Error(String(r.status));await r.json();toast('Copia creada correctamente.')}catch(e){toast('No se pudo crear la copia.')}});refresh();searchRuns(false);loadLauncherIcons().catch(error=>console.warn('Iconos del launcher:',error));setInterval(refresh,5000);
$('showPairing').addEventListener('click',async()=>{const result=$('pairingResult');try{renderPairingCode(await get('/api/pairing'));}catch(error){result.hidden=false;result.textContent=`No se pudo obtener el código: ${String(error)}`;}});

$('saveBaseline').addEventListener('click',async()=>{const c=data.current;if(!c?.detected)return;const replace=!!(c.baseline&&c.baseline.build_compatible!==false&&c.baseline.profile_compatible!==false);const message=replace?'Vas a reemplazar el Default de este paquete. El anterior se conservará en el historial. Confirmás que esta configuración es la que querés usar como referencia?':'Vas a guardar la configuración actual como Default para este paquete y perfil. Confirmás que esta es la referencia que querés conservar?';if(!confirm(message))return;try{const response=await fetch('/api/tuning-baseline',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({config_id:c.config_id,source_timestamp:c.received_at,replace,confirm:'I_CONFIRM_FACTORY_DEFAULT'}),cache:'no-store'});const body=await response.json();if(!response.ok)throw new Error(body.error||'No se pudo guardar');toast(replace?'Default reemplazado; el anterior quedó archivado.':'Default guardado para este paquete.');await refresh();}catch(error){toast(String(error.message||error));}});
