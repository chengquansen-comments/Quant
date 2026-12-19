const vm=require('vm'),fs=require('fs'),s=fs.readFileSync(process.argv[2],'utf8').split('<script>')[1].split('</script>')[0],elems={};
const document={getElementById(x){return elems[x]??={value:''}}};
document.getElementById('cost').value='main';document.getElementById('mode').value='normal';vm.runInNewContext(s,{document})
for (const c of ['main','stress'])for(const q of ['normal','native','half','delay'])for(let i=0;i<8;i++){elems.cost.value=c;elems.mode.value=q;elems.pick.value='A'+i;elems.cost.oninput();for (let k of ['front','chart','main','all']) if(/NaN|undefined|Infinity/.test(elems[k].innerHTML))throw Error(k)}
console.log('64 states passed')
