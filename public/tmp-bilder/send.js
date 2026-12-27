(async()=>{const n=(location.hash||'#1').slice(1)==='2'?'2':'1';
const b=await (await fetch(n+'.png')).arrayBuffer();
const s=document.getElementById('s');
if(window.opener){window.opener.postMessage({lkBild:n,buf:b},'*');s.textContent='sent '+n+' '+b.byteLength;}else s.textContent='no opener';})();
