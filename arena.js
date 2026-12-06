'use strict';
const $=id=>document.getElementById(id);
for(const id of ['team','turn','scTeam']) for(let i=0;i<6;i++) $(id).add(new Option('Đội '+(i+1),i));
let ws, s, login, retry, attempts=0, snapshotOffset=0, samples=[], samplesAt=0, ac, previous, finalTick, ballotSlot, answerDraft, answerSlot;
const mono=()=>performance.now()/1000;
const status=(text)=>{$('status').textContent=text;};
const error=(text)=>{$('message').textContent=text;$('message').hidden=!text;};
function send(action,data={}){
  if(ws?.readyState!==WebSocket.OPEN || !s){error('Chưa kết nối. Kiểm tra lại trước khi thao tác.');return false;}
  ws.send(JSON.stringify({action,slot:s.slot,...data}));return true;
}
function connect(){
  clearTimeout(retry);error('');status('Đang kết nối…');$('join').disabled=true;
  let fatal=false; samples=[];samplesAt=0;previous=null;
  ws=new WebSocket((location.protocol==='https:'?'wss':'ws')+'://'+location.host+'/ws');
  ws.onopen=()=>ws.send(JSON.stringify(login));
  ws.onmessage=e=>{
    const d=JSON.parse(e.data);
    if(d.type==='error'){fatal=!!d.fatal;error(d.error);return;}
    if(d.type==='results_file'){
      const bytes=Uint8Array.from(atob(d.content),c=>c.charCodeAt(0));
      const url=URL.createObjectURL(new Blob([bytes],{type:'application/octet-stream'}));
      const a=document.createElement('a');a.href=url;a.download=d.name;a.click();
      setTimeout(()=>URL.revokeObjectURL(url),3000);return;
    }
    if(d.type==='backup'){
      const url=URL.createObjectURL(new Blob([JSON.stringify(d.backup,null,2)],{type:'application/json'}));
      const a=document.createElement('a');a.href=url;a.download='pks-backup-'+new Date().toISOString().replace(/[:.]/g,'-')+'.json';
      a.click();setTimeout(()=>URL.revokeObjectURL(url),3000);return;
    }
    if(d.type==='pong'){
      const end=mono(),rtt=end-d.client;
      if(rtt>=0&&rtt<5){samples.push({rtt,offset:d.now-(d.client+end)/2});samples=samples.slice(-8);samplesAt=end;}
      return;
    }
    if(d.type!=='state')return;
    const first=!previous;
    snapshotOffset=d.now-mono();s=d;attempts=0;
    $('login').hidden=true;$('game').hidden=false;$('rehearsal').hidden=!d.rehearsal;
    status('● Đã kết nối · '+(s.role==='team'?'Đội '+(s.team+1):s.role==='admin'?'Điều hành':s.role==='judge'?'Giám khảo '+(s.team+1):'Sân khấu'));
    render();stageEffects(d);
    if(first){ send('ping',{client:mono()}); if(s.role==='screen'&&ac?.state==='running')send('stage_ready',{ready:true}); }
  };
  ws.onclose=()=>{
    status('Mất kết nối · Đang chờ máy chủ');
    s=null; previous=null;$('game').hidden=true;$('login').hidden=false;$('join').disabled=false;
    if(!fatal && attempts<7) retry=setTimeout(connect,Math.min(12000,700*2**attempts++));
    else status('Chưa kết nối · Kiểm tra mã truy cập hoặc thử lại.');
  };
}
$('role').onchange=()=>{
  const role=$('role').value;
  $('team').hidden=!['team','judge'].includes(role);
  $('team').replaceChildren(...Array.from({length:role==='judge'?15:6},
    (_,i)=>new Option((role==='judge'?'Giám khảo ':'Đội ')+(i+1),i)));
};
$('login').onsubmit=e=>{e.preventDefault();if(ws?.readyState===0||ws?.readyState===1)return;login={role:$('role').value,team:+$('team').value,code:$('code').value};$('code').value='';attempts=0;connect();};
function node(tag,text,cls){const e=document.createElement(tag);e.textContent=text;if(cls)e.className=cls;return e;}
function btn(parent,text,fn,disabled=false,cls=''){const b=node('button',text,cls);b.onclick=fn;b.disabled=disabled;parent.append(b);}
function render(){
  const q=s.question,admin=s.role==='admin',team=s.role==='team',stage=s.role==='screen';
  $('admin').hidden=!admin;$('stagePanel').hidden=!stage;document.body.classList.toggle('stage',stage);
  $('scores').replaceChildren(...s.scores.map((p,i)=>node('div','Đội '+(i+1)+' • '+p+' điểm','score')));
  $('round').textContent=['','VÒNG 1: KHỞI ĐỘNG','VÒNG 2: MẢNH GHÉP LỊCH SỬ','VÒNG 3: VỀ ĐÍCH'][s.round]+(s.opened||admin?' | Câu '+(s.index+1):'');
  $('question').textContent=q.text||'Chờ điều hành / đội đến lượt chọn';
  for(const id of ['options','tiles','buzz','info'])$(id).replaceChildren();
  if(answerSlot!==s.slot){answerDraft=null;answerSlot=s.slot;}
  const final=s.final, canAnswer=team&&s.phase==='open'&&(!final||s.eligible.includes(s.team));
  if(s.round===1||final) {
    (q.options||[]).forEach((v,i)=>btn($('options'),'ABCD'[i]+'. '+v,()=>{answerDraft='ABCD'[i];render();},!canAnswer||!!s.mine,'option '+((s.revealed||final?.step==='result')&&q.correct==='ABCD'[i]?'green correct':(s.mine?.answer??answerDraft)==='ABCD'[i]?'green':'')));
    if(canAnswer&&!s.mine)btn($('options'),'Gửi đáp án',()=>send('answer',{value:answerDraft}),!answerDraft);
  }
  if(s.round===2&&!s.obstacle){
    for(let i=0;i<6;i++)btn($('tiles'),s.tiles.includes(i)?'Mảnh '+(i+1)+' đã mở':s.used.includes(i)?'Đã chọn':'Ô '+(i+1),()=>send('pick',{value:i}),s.used.includes(i)||!team||s.team!==s.turn||s.phase!=='idle','tile');
    $('info').append(node('p','Đội đến lượt: '+(s.turn+1)));
  }
  $('tiles').classList.toggle('photoTiles',stage&&!!s.obstacle);
  if(s.obstacle){
    const ob=s.obstacle;
    const actions={
      preview:['Phát hiệu lệnh','ob_start'],steal_ready:['Mở quyền cướp gợi ý','ob_steal'],
      reveal_ready:['Công bố gợi ý','ob_reveal'],keyword_ready:['Mở quyền đoán từ khóa','ob_keyword'],
      clue_done:['Tiếp tục','ob_next'],image_done:['Kết thúc hình này','ob_next']
    };
    $('info').append(node('p',ob.step==='draw'?'Bốc thăm · Đội '+(ob.draw_turn+1):
      ob.step==='complete'?'Đã hoàn thành sáu hình':'Hình '+(ob.image+1)+' · Đội chủ '+(ob.owner+1)));
    if(team&&ob.step==='draw'&&s.team===ob.draw_turn)btn($('tiles'),'Bốc thăm hình',()=>send('ob_draw'));
    if(!['draw','complete'].includes(ob.step))for(let clue=0;clue<4;clue++){
      const opened=ob.opened.includes(clue);
      if(stage&&ob.tiles?.[clue]){
        const photo=node('img','','photoTile');
        photo.src=ob.tiles[clue];photo.alt='Mảnh ảnh '+(clue+1);
        $('tiles').append(photo);
        continue;
      }
      btn($('tiles'),opened?'Gợi ý '+(clue+1)+' đã mở':'Gợi ý '+(clue+1),
        ()=>send('ob_choose',{value:clue}),opened||!team||ob.step!=='choose'||s.team!==ob.owner,'tile');
    }
    if(ob.winner!==null)$('buzz').append(node('p','Giành quyền: Đội '+(ob.winner+1)));
    if(team&&s.phase==='buzz')btn($('buzz'),'GIÀNH QUYỀN',()=>send('ob_buzz'),!s.eligible.includes(s.team),'red big');
    if(admin&&!s.paused_phase){
      const action=actions[ob.step];
      if(action)btn($('info'),action[0],()=>send(action[1]));
      if(['own','steal_answer','keyword_answer'].includes(ob.step)){
        btn($('info'),'Đúng',()=>send('ob_judge',{correct:true}));
        btn($('info'),'Sai',()=>send('ob_judge',{correct:false}));
      }
      if(!['draw','complete'].includes(ob.step))btn($('info'),'Hủy và thay hình',()=>{
        const reason=prompt('Lý do hủy hình đã được BGK xác nhận');
        if(reason?.trim()&&confirm('Hủy điểm của hình và thay bằng bộ dự phòng?'))
          send('ob_replace',{reason:reason.trim()});
      });
    }
  }
  if(s.buzz.length)$('buzz').append(node('div','Giành quyền: Đội '+(s.buzz[0]+1)));
  if(team&&!s.obstacle&&s.phase==='buzz')btn($('buzz'),'🔔 GIÀNH QUYỀN '+(s.kind==='keyword'?'TỪ KHÓA':'TRẢ LỜI'),()=>send('buzz'),!s.eligible.includes(s.team),'red big');
  $('info').append(node('p','Trạng thái: '+({idle:'Chờ',open:'Đang trả lời',closed:'Đã khóa',buzz:'Mở chuông'}[s.phase])+(s.expired?' • Hết giờ':'')+' • Đã nộp: '+(s.round===3?s.practice_submitted.length:s.submitted.length)));
  if(s.paused_remaining!==null)$('info').append(node('p','Đang tạm dừng'));
  if(s.round===1&&s.opened){
    $('info').append(node('p', 'Đã nộp: '+(s.submitted.map(t=>'Đội '+(+t+1)).join(', ')||'Chưa có đội nào')));
    for(const row of s.round_one_result) $('info').append(node('p','Hạng '+row.rank+' · Đội '+(row.team+1)+' · '+row.points+' điểm'));
  }
  if(s.mine)$('info').append(node('p','Đã nộp '+s.mine.answer+(final?'':' ('+s.mine.seconds+' giây)')));
  if(q.correct||q.guide)$('info').append(node('p','Đáp án / hướng dẫn: '+(q.correct||q.guide)));
  if(q.keyword)$('info').append(node('p','Từ khóa: '+q.keyword));
  const finale=s.round===3, judge=s.role==='judge';
  const finaleLabels={prepare:'Hội ý',ready:'Chờ hiệu lệnh trình bày',present:'Trình bày',scoring:'Ban Giám khảo đang chấm',published:'Đã công bố điểm'};
  $('finaleControls').hidden=!finale;
  $('ballot').hidden=!(finale&&s.finale_stage==='scoring'&&(admin||judge&&!s.my_ballot));
  $('ballotJudgeLabel').hidden=!admin;
  if(s.slot!==ballotSlot){$('ballot').reset();ballotSlot=s.slot;}
  if(finale&&!final){
    $('info').append(node('p','Đội đến lượt: '+(s.turn+1)+' · '+(finaleLabels[s.finale_stage]||'Chờ bốc thăm')));
    if(team&&s.team===s.turn&&s.phase==='idle')btn($('tiles'),'Bốc thăm tình huống',()=>send('pick',{value:0}));
    if(s.finale_stage==='published')$('info').append(node('p','Điểm Về đích: '+s.finale_points[s.turn].toFixed(1)));
    if(judge&&s.my_ballot)$('info').append(node('p','Phiếu của thầy/cô đã được lưu.'));
  }
  $('resultsPanel').hidden=final?.step!=='done';
  if(final){
    $('round').textContent=final.step==='done'?'XẾP HẠNG CHUNG CUỘC':'CÂU HỎI PHỤ · '+(final.index+1);
    if(final.step!=='done')$('info').append(node('p','Các đội phân hạng: '+final.eligible.map(t=>t+1).join(', ')));
    if(final.step==='result')$('info').append(node('p',final.winner===null?
      'Chưa phân định được, sử dụng câu khác.':'Đội '+(final.winner+1)+' được xếp trên trong nhóm.'));
    if(admin){
      const control={preview:['Bắt đầu 15 giây','tie_start'],closed:['Công bố đáp án','tie_reveal'],
        result:['Tiếp tục phân hạng','tie_next']}[final.step];
      if(control)btn($('info'),control[0],()=>send(control[1]),s.paused_remaining!==null);
    }
    if(final.step==='done'){
      const header=node('tr','');
      header.append(...['Hạng','Đội','Vòng 1','Vòng 2','Vòng 3','Tổng điểm'].map(x=>node('th',x)));
      $('resultsTable').replaceChildren(header,...final.rows.map(row=>{
        const tr=node('tr','');
        tr.append(...[row.rank,'Đội '+row.team,row.round1,row.round2,row.round3,row.total].map(x=>node('td',x)));
        return tr;
      }));
      $('exportResults').replaceChildren();
      if(admin)for(const [fmt,label] of [['xlsx','Excel'],['csv','CSV'],['json','JSON']])
        btn($('exportResults'),label,()=>send('export_results',{format:fmt}));
    }
  }
  if(admin){
    $('turn').value=s.turn;$('log').textContent=s.log.join('\n');$('bank').value=s.bank;$('bank').disabled=s.opened||s.round!==1||s.index!==0;
    $('closeLegacy').hidden=s.round!==2||!!s.obstacle;
    $('legacyBuzz').hidden=!!s.obstacle;
    $('rankFinal').disabled=!!final||Object.keys(s.finale_results).length!==6;
    $('present').disabled=s.finale_stage!=='ready';
    $('finishPresent').disabled=s.finale_stage!=='present'||s.paused_remaining!==null;
    $('publishFinale').disabled=s.finale_stage!=='scoring'||Object.keys(s.judging).length!==s.judge_count;
    const pending=Array.from({length:s.judge_count},(_,i)=>i).filter(i=>!s.judging[i]);
    const previousJudge=$('ballotJudge').value;
    $('ballotJudge').replaceChildren(...pending.map(i=>new Option('Giám khảo '+(i+1),i)));
    if(pending.some(i=>String(i)===previousJudge))$('ballotJudge').value=previousJudge;
    if(!pending.length)$('ballot').hidden=true;
    $('preview').disabled=s.round!==1||s.phase!=='idle'||s.opened;
    $('resume').disabled=s.paused_remaining===null;
    $('replaceRoundOne').disabled=s.round!==1||s.phase!=='closed';
    $('open').disabled=s.round!==1||s.phase!=='idle';$('undo').disabled=!s.can_undo||['open','buzz'].includes(s.phase);
    $('mute').textContent=s.audio.mute?'Bật âm thanh':'Tắt âm thanh';$('volume').value=s.audio.volume;
    $('stageReady').textContent=s.stage_ready?'Sân khấu đã kích hoạt âm thanh.':'Chưa nhận tín hiệu kích hoạt từ sân khấu.';
    const n=s.main_count;
    if($('reserveTarget').options.length!==n)$('reserveTarget').replaceChildren(...Array.from({length:n},(_,i)=>new Option('Ô '+(i+1),i)));
    if($('reserveTarget').dataset.slot!==s.slot){$('reserveTarget').value=s.index;$('reserveTarget').dataset.slot=s.slot;}
    const deckKey=JSON.stringify(s.reserve_titles);
    if($('reserveChoice').dataset.deck!==deckKey){
      $('reserveChoice').replaceChildren(...s.reserve_titles.map((v,i)=>new Option((i+1)+'. '+v.slice(0,90),i)));$('reserveChoice').dataset.deck=deckKey;
    }
    $('reserve').disabled=s.phase!=='idle'||s.bank!=='main';
    $('reserveStatus').textContent=s.reserve_index===null?'Ô đang hiển thị dùng câu chính.':'Ô đang hiển thị: dự phòng '+(s.reserve_index+1)+'.';
    for(const [t,v] of Object.entries(s.answers))$('info').append(node('p','Đội '+(+t+1)+': '+v.answer+' · '+v.seconds+' giây'));
    if(finale&&s.finale_stage==='scoring')$('info').append(node('p','Đã nhận '+Object.keys(s.judging).length+'/'+s.judge_count+' phiếu'));
  }
}
document.querySelectorAll('[data-round]').forEach(b=>b.onclick=()=>send('round',{value:+b.dataset.round}));
document.querySelectorAll('[data-action]').forEach(b=>b.onclick=()=>send(b.dataset.action));
document.querySelectorAll('[data-cue]').forEach(b=>b.onclick=()=>send('audio',{cue:b.dataset.cue}));
$('mute').onclick=()=>send('audio',{mute:!s.audio.mute});
$('volume').onchange=()=>send('audio',{volume:+$('volume').value});
$('turn').onchange=()=>send('turn',{value:+$('turn').value});
$('open').onclick=()=>send('open');
$('resume').onclick=()=>send('resume');
$('buzzQuestion').onclick=()=>send('buzzopen',{kind:'question',duration:+$('duration').value});
$('buzzKeyword').onclick=()=>send('buzzopen',{kind:'keyword',duration:+$('duration').value});
$('score').onclick=()=>{
  const reason=prompt('Lý do điều chỉnh đã được Ban Giám khảo xác nhận');
  if(reason?.trim())send('score',{team:+$('scTeam').value,points:+$('points').value,reason:reason.trim()});
};
$('printResults').onclick=()=>window.print();
$('ballot').onsubmit=e=>{
  e.preventDefault();
  const criteria=['criterion1','criterion2','criterion3'].map(id=>$(id).valueAsNumber);
  if(confirm('Xác nhận phiếu chấm?'))send('ballot',{judge:+$('ballotJudge').value,criteria});
};
$('replaceRoundOne').onclick=()=>{
  const reason=prompt('Lý do hủy câu đã được Ban Giám khảo xác nhận');
  if(reason?.trim()&&confirm('Hủy điểm của câu hiện tại và thay bằng câu dự phòng đang chọn?'))
    send('replace_round_one',{value:+$('reserveChoice').value,reason:reason.trim()});
};
$('undo').onclick=()=>send('undo');
$('reserve').onclick=()=>send('reserve',{value:+$('reserveChoice').value,target:+$('reserveTarget').value});
$('bank').onchange=()=>send('bank',{value:$('bank').value});
$('importBank').onchange=async()=>{
  const file=$('importBank').files[0];$('importBank').value='';
  if(!file)return;
  if(file.size>500000){error('Tệp nhập quá lớn.');return;}
  if(!confirm('Nhập ngân hàng Vòng 1 và Vòng 3 sau khi kiểm tra?'))return;
  const bytes=new Uint8Array(await file.arrayBuffer());
  let binary='';
  for(let i=0;i<bytes.length;i+=8192)binary+=String.fromCharCode(...bytes.subarray(i,i+8192));
  send('import_bank',{filename:file.name,content:btoa(binary)});
};
$('restore').onchange=async()=>{
  const f=$('restore').files[0];$('restore').value='';if(!f)return;
  if(f.size>900000){error('Bản sao quá lớn.');return;}
  if(!confirm('Phục hồi bản sao? Kết quả hiện tại được lưu thành tệp riêng trên máy chủ.'))return;
  try{send('restore',{backup:JSON.parse(await f.text())});}catch(e){error('Tệp JSON không hợp lệ.');}
};
$('fullscreen').onclick=()=>document.documentElement.requestFullscreen?.().catch(()=>{});
document.addEventListener('keydown',e=>{
  if(!s||s.role!=='team'||e.repeat||/INPUT|TEXTAREA|SELECT|BUTTON/.test(e.target.tagName))return;
  if((s.round===1||s.final?.step==='open'&&s.eligible.includes(s.team))&&s.phase==='open'&&!s.mine&&/^[a-d]$/i.test(e.key)){answerDraft=e.key.toUpperCase();render();}
  if(s.phase==='buzz'&&e.code==='Space'&&s.eligible.includes(s.team)){e.preventDefault();send(s.obstacle?'ob_buzz':'buzz');}
});
const tones={test:[440,660],intro:[262,330,392,523,659],round:[392,523,659],open:[440,660],buzz:[880,1175,880],end:[330,220],right:[523,659,784,1047],wrong:[220,165],tile:[330,440,660,880],tick:[740],win:[392,523,659,784,1047,784,1047]};
$('enableAudio').onclick=async()=>{
  if(s?.role!=='screen')return;
  try{
    ac=ac||new (window.AudioContext||window.webkitAudioContext)();
    ac.onstatechange=()=>{if(s?.role==='screen')send('stage_ready',{ready:ac.state==='running'});};
    await ac.resume();
    if(ac.state!=='running')throw new Error();
    send('stage_ready',{ready:true});$('localAudio').textContent='Loa đã kích hoạt';tone('test');
  }catch(e){$('localAudio').textContent='Không kích hoạt được. Kiểm tra quyền âm thanh.';}
};
function tone(name){
  if(s?.role!=='screen'||!ac||ac.state!=='running'||s.audio.mute||!s.audio.volume)return;
  (tones[name]||[]).forEach((v,i)=>{const o=ac.createOscillator(),g=ac.createGain(),a=ac.currentTime+i*.12;o.frequency.value=v;g.gain.setValueAtTime(.001,a);g.gain.exponentialRampToValueAtTime(Math.max(.001,s.audio.volume*.002),a+.015);g.gain.exponentialRampToValueAtTime(.001,a+.22);o.connect(g);g.connect(ac.destination);o.start(a);o.stop(a+.24);});
}
function stageEffects(d){
  if(d.role==='screen'&&previous){
    if(d.audio.seq!==previous.audio.seq)tone(d.audio.cue);
    else if(d.final?.step==='done'&&previous.final?.step!=='done')tone('win');
    else if(d.round!==previous.round)tone('round');
    else if(d.obstacle?.winner!==null&&d.obstacle?.winner!==undefined&&d.obstacle.winner!==previous.obstacle?.winner)tone('buzz');
    else if(d.obstacle&&d.obstacle.opened.length>(previous.obstacle?.opened.length??0))tone('tile');
    else if(d.buzz.length&&(!previous.buzz.length||d.slot!==previous.slot))tone('buzz');
    else if(d.tiles.length>previous.tiles.length)tone('tile');
    else if(d.expired&&!previous.expired)tone('end');
    else if(['open','buzz'].includes(d.phase)&&(d.phase!==previous.phase||d.deadline!==previous.deadline)){tone('open');finalTick=null;}
  }
  previous=d;
}
setInterval(()=>{if(s)send('ping',{client:mono()});},4000);
setInterval(()=>{
  if(!s)return;
  const preferred=mono()-samplesAt<12?samples.reduce((a,v)=>!a||v.rtt<a.rtt?v:a,null):null;
  const now=mono()+(preferred?.offset??snapshotOffset);
  const left=s.expired?0:Math.max(0,Math.ceil(s.paused_remaining??(s.deadline-now)));
  $('timer').textContent=s.deadline||s.expired||s.paused_remaining!==null?String(Math.floor(left/60)).padStart(2,'0')+':'+String(left%60).padStart(2,'0'):'—';
  $('timer').classList.toggle('urgent',left>0&&left<=5);
  if(s.role==='screen'&&['open','buzz'].includes(s.phase)&&left>0&&left<=5&&left!==finalTick){finalTick=left;tone('tick');}
},100);
