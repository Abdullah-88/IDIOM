#ifdef R56_SHARED
#include "idiom_shared_runtime.h"
#else
#include "idiom_stage0_runtime.h"
#include "allocator.h"
#include "idiom_resource_abi_impl.h"
#endif
#include <assert.h>
#include <fcntl.h>
#include <unistd.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define N 64
#define PRE 200
#define POST 201
static size_t fail_at,allocations;
void *r56_alloc(size_t n,size_t s){if(fail_at && ++allocations==fail_at)return NULL;return calloc(n,s);}
static void schedule(size_t n,int mutation){
    uint64_t sites[N]; unsigned char rows[3*N];
    int64_t origins[]={300,PRE,POST};const char *issues[]={"","FileResourceFailure","FileResourceFailure"};
    for(size_t j=0;j<n;j++){sites[j]=n-j;rows[j]=4;rows[n+j]=2;rows[2*n+j]=4;}
    if(mutation==1)rows[n]=4;
    if(mutation==2)rows[2*n]=2;
    if(mutation==3)rows[0]=2;
    if(mutation==4)origins[1]++;
    if(mutation==5)origins[2]++;
    if(mutation==6)issues[1]="OtherFailure";
    if(mutation==7)issues[2]="OtherFailure";
    /* Rejected schedules still need a valid normal cleanup row after the
       negative check; use an explicit transfer row for the still-live plan. */
    unsigned char allrows[4*N];memcpy(allrows,rows,3*n);memset(allrows+3*n,2,n);
    unsigned char allmodes[]={0,1,1,0};int64_t allorigins[]={300,origins[1],origins[2],301};
    const char *allissues[]={"",issues[1],issues[2],""};
    idiom_issue_resource_plan(sites,n);idiom_issue_resource_exit_plan(allrows,allorigins,allmodes,4);idiom_issue_resource_exact_exception(allissues,4);
}
static void unchanged(const idiom_rabi_owner *out,size_t n){for(size_t j=0;j<n;j++)assert(out[j].frame==99 && out[j].slot==77 && out[j].ticket==88 && out[j].generation==66);}
static void run(size_t n,int mutation,size_t fault,int behavior){
    void *mark=idiom_issue_mark();idiom_issue_push();
    if(setjmp(*idiom_issue_env())==0){
        schedule(n,mutation);idiom_file_token tokens[N];uint64_t tickets[N],sites[N];idiom_rabi_owner out[N];
        for(size_t j=0;j<n;j++)tokens[j]=idiom_file_open_planned(j%2?"/dev/null":"/dev/zero",j+1);
        /* Rotate argument order, distinct from acquisition and cleanup order for n>2. */
        for(size_t j=0;j<n;j++){size_t k=(j+1)%n;tickets[j]=tokens[k].ticket;sites[j]=k+1;out[j]=(idiom_rabi_owner){99,77,88,66};}
        idiom_issue_note_origin(mark,PRE);
        if(behavior==1){tickets[0]=tickets[1];}
        if(behavior==2){sites[0]=sites[1];}
        if(behavior==3){sites[0]=n+1;}
        if(behavior==4){tickets[0]++;}
        if(behavior==5){uint64_t temp=tickets[0];tickets[0]=tickets[1];tickets[1]=temp;}
        fail_at=fault;allocations=0;
        idiom_rabi_status r=idiom_rabi_enter_planned_files_staged(tickets,sites,n,PRE,behavior==6?PRE:POST,out);
        fail_at=0;
        if(mutation || (behavior>=1 && behavior<=6) || fault){
            assert(r==(fault?IDIOM_RABI_NOMEM:IDIOM_RABI_INVALID));unchanged(out,n);
            for(size_t j=0;j<n;j++)assert(idiom_file_read_byte_scoped(tokens[j])==(j%2?-1:0));
            if(fault && behavior==8)idiom_rabi_raise("FileResourceFailure","precommit allocation failure");
            idiom_issue_pop();return;
        }
        assert(r==IDIOM_RABI_OK);
        for(size_t j=0;j<n;j++){
            int64_t b=7;assert(out[j].frame==out[0].frame && out[j].slot==j && out[j].ticket!=tickets[j]);
            assert(idiom_rabi_file_read_byte(out[j],&b)==IDIOM_RABI_OK && b==(((j+1)%n)%2?-1:0));
            if(j%2==0)assert(idiom_rabi_file_close(out[j])==IDIOM_RABI_OK);
        }
        if(behavior==7)idiom_rabi_raise("FileResourceFailure","postcommit failure");
        assert(idiom_rabi_finish(out[0].frame)==IDIOM_RABI_OK);
        for(size_t j=0;j<n;j++){int64_t b=123;assert(idiom_rabi_file_read_byte(out[j],&b)==IDIOM_RABI_INVALID && b==123);}
        int sentinel=open("/dev/null",O_RDONLY);assert(sentinel>=0);idiom_issue_pop();assert(fcntl(sentinel,F_GETFD)>=0);assert(close(sentinel)==0);return;
    }
    assert(behavior==7 || behavior==8);assert(!strcmp(idiom_issue_take("FileResourceFailure"),behavior==8?"precommit allocation failure":"postcommit failure"));
}
static int descriptors(void){int n=0;for(int fd=0;fd<128;fd++)if(fcntl(fd,F_GETFD)>=0)n++;return n;}
static void partial_open(void){
    void *mark=idiom_issue_mark();idiom_issue_push();
    if(setjmp(*idiom_issue_env())==0){
        const uint64_t sites[]={2,1};const unsigned char rows[]={1,2};const int64_t origins[]={22};const unsigned char modes[]={1};const char *issues[]={"FileResourceFailure"};
        idiom_issue_resource_plan(sites,2);idiom_issue_resource_exit_plan(rows,origins,modes,1);idiom_issue_resource_exact_exception(issues,1);
        (void)idiom_file_open_planned("/dev/zero",1);idiom_issue_note_origin(mark,22);
        (void)idiom_file_open_planned("/dev/null/invalid",2);abort();
    }
    (void)idiom_issue_take("FileResourceFailure");
}
static void post_read_failure(void){
    void *mark=idiom_issue_mark();idiom_issue_push();
    if(setjmp(*idiom_issue_env())==0){
        schedule(2,0);idiom_file_token f=idiom_file_open_planned("/dev/zero",1),d=idiom_file_open_planned("/",2);
        const uint64_t tickets[]={f.ticket,d.ticket},sites[]={1,2};idiom_rabi_owner out[2];
        idiom_issue_note_origin(mark,PRE);assert(idiom_rabi_enter_planned_files_staged(tickets,sites,2,PRE,POST,out)==IDIOM_RABI_OK);
        int64_t byte=-1;assert(idiom_rabi_file_read_byte(out[0],&byte)==IDIOM_RABI_OK && byte==0);
        (void)idiom_rabi_file_read_byte(out[1],&byte);abort();
    }
    assert(!strcmp(idiom_issue_take("FileResourceFailure"),"cannot read byte"));
}
int main(int argc,char **argv){size_t cases=0;int base=descriptors();
    if(argc>1){(void)argv;run(64,0,0,0);run(64,0,65,8);run(64,0,0,7);assert(descriptors()==base);idiom_cleanup();puts("PASS 3 cases at 64-owner limit");return 0;}
    for(size_t n=2;n<=8;n++){
        for(int i=0;i<50;i++){run(n,0,0,0);run(n,0,0,7);cases+=2;}
        for(size_t f=1;f<=n+1;f++){run(n,0,f,0);run(n,0,f,8);cases+=2;}
        for(int m=1;m<=7;m++){run(n,m,0,0);cases++;}
        for(int b=1;b<=6;b++){run(n,0,0,b);cases++;}
        assert(descriptors()==base);
    }
    for(int i=0;i<50;i++){partial_open();post_read_failure();cases+=2;assert(descriptors()==base);}
    idiom_cleanup();printf("PASS %zu cases: simultaneous transfer, all allocation faults, invalid inputs, exact exceptional cleanup\n",cases);return 0;
}
