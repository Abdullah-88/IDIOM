const fs=require('node:fs'), assert=require('node:assert/strict')
const memory=new WebAssembly.Memory({initial:4}), bytes=new Uint8Array(memory.buffer)
const blocks=new Map(), files=new Set()
let cursor, attempts, stop, serial
function allocate(n){
    if(++attempts===stop)return 0
    const ptr=cursor
    cursor+=(n+7)&~7
    assert(cursor<180000)
    bytes.fill(0,ptr,ptr+n)
    blocks.set(ptr,n)
    return ptr
}
function free(p){if(p)assert(blocks.delete(p))}
const env={
    __linear_memory:memory,
    __stack_pointer:new WebAssembly.Global({value:'i32',mutable:true},240000),
    __indirect_function_table:new WebAssembly.Table({element:'anyfunc',initial:16}),
    memset:(p,x,n)=>{bytes.fill(x,p,p+n);return p},
    calloc:(n,w)=>allocate(n*w),
    realloc:(p,n)=>{
        const q=allocate(n)
        if(q&&p){
            assert(blocks.has(p))
            bytes.copyWithin(q,p,p+blocks.get(p))
            free(p)
        }
        return q
    },free,
    fopen:()=>{if(++attempts===stop)return 0;files.add(++serial);return serial},
    fclose:p=>{assert(files.delete(p));return 0}
}
const mod=new WebAssembly.Module(fs.readFileSync(process.argv[2]))
const {trial}=new WebAssembly.Instance(mod,{env}).exports
let total=0
for(const width of [0,1,4,5,16,17,65,129]){
    let limit=0
    for(stop=0;stop<=limit;stop++){
        cursor=4096
        attempts=serial=0
        assert.equal(trial(width),stop?0:1)
        assert.equal(blocks.size+files.size,0)
        if(!stop)limit=attempts
        else assert.equal(attempts,stop)
        total++
    }
}
console.log('PASS wasm32 tree runtime with simulated file and allocation imports',total,'cases')
