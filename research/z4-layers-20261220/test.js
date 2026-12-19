const fs=require('fs'),vm=require('vm'),html=fs.readFileSync(require('path').join(__dirname,'layers.html'),'utf8'),s=html.split('<script>')[1].split('</script>')[0]
const d={};let doc={getElementById:x=>d[x]??={value:''}}
doc.getElementById('cost').value='main';doc.getElementById('route').value='path'
const ctx=vm.createContext({document:doc});vm.runInContext(s,ctx)
let n=0
for(const cost of ['main','stress'])for(const route of ['path','outer','inner']){
d.cost.value=cost;d.route.value=route;d.route.onchange()
for(let i=0;i<(route=='path'?1:6);i++)for(let j=1;j<(route=='path'?10:4);j++){
d.perm.value=''+i;vm.runInContext('selected='+j+';render()',ctx)
if(/undefined|NaN|Infinity/.test(d.table.innerHTML+d.delta.innerHTML))throw Error('invalid')
n++}}
console.log(n,'dashboard combinations valid')
