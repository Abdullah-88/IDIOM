const fs = require('node:fs')
const module91 = new WebAssembly.Module(fs.readFileSync(process.argv[2]))
const imports = {
  __linear_memory: new WebAssembly.Memory({initial: 4}),
  __stack_pointer: new WebAssembly.Global({value:'i32',mutable:true},196608),
  __indirect_function_table: new WebAssembly.Table({element:'anyfunc',initial:16})
}
const {trial} = new WebAssembly.Instance(module91,{env:imports}).exports
let count=0
for(let width=0;width<=64;width++){
  for(let limit=0;limit<=width;limit++){
    for(const reject of [0,1]){
      if(trial(width,limit,reject)!==1)throw Error([width,limit,reject].join(','))
      count++
    }
  }
}
console.log('PASS wasm32 borrow batch component with instrumented provider, '+count+' cases')
