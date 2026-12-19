const fs=require('fs'),vm=require('vm'),html=fs.readFileSync(require('path').join(__dirname,'active.html'),'utf8'),s=html.split('<script>')[1].split('</script>')[0]
const d={},doc={getElementById:x=>d[x]??={value:''}}
doc.getElementById('cost').value='main'
const ctx=vm.createContext({document:doc});vm.runInContext(s,ctx)
for(let c of ['main','stress'])for(let i=0;i<9;i++){
d.cost.value=c;ctx.show(i?'N'+i:'O0')
for(let k of ['grid','from','to','compare','ext'])if(!d[k].innerHTML||/undefined|NaN|Infinity/.test(d[k].innerHTML))throw Error(k)
}
console.log('18 dashboard views verified')
