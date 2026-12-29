/* Compile against the generated compiler profile with -DIDIOM_BOOTSTRAP_C. */
#define main idiom_test_driver
#include IDIOM_BOOTSTRAP_C
#undef main
#include <assert.h>
static void compare102(uint64_t mask){
    char owners[65]={0};
    size_t used=0;
    for(unsigned j=0;j<64;j++)if(mask&(UINT64_C(1)<<j))owners[used++]=(char)(j+33);
    bool prefix=(mask&(mask+1))==0;
    assert(idiom_r_r102_recovery(true,false,11,"000",true,owners)==prefix);
    assert(idiom_r_r102_recovery(true,false,11,"000",false,owners));
    assert(!idiom_r_r102_recovery(true,false,11,"010",false,owners));
}
int main(void){
    for(uint64_t i=0;i<65536;i++)compare102(i);
    for(unsigned j=0;j<64;j++){
        compare102(UINT64_C(1)<<j);
        compare102((UINT64_C(1)<<j)-1);
    }
    compare102(UINT64_MAX);
    assert(!idiom_r_r102_recovery(true,false,12,"",false,""));
    assert(!idiom_r_r102_recovery(true,true,0,"",false,""));
    assert(!idiom_r_r102_recovery(false,false,0,"",false,""));
    puts("PASS IDIOM recovery parity on all 16-bit masks, 64-bit boundaries, mutable slots, nesting, entry and network conditions");
}
