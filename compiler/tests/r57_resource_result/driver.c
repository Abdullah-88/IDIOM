#ifdef R56_SHARED
#include "idiom_shared_runtime.h"
#else
#include "allocator.h"
#include "idiom_resource_abi_impl.h"
#endif
#include <assert.h>
#include <fcntl.h>
#include <unistd.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
static size_t fail_at,allocations;
void *r56_alloc(size_t n,size_t s){if(fail_at && ++allocations==fail_at)return NULL;return calloc(n,s);}
static const idiom_rabi_type types[]={IDIOM_RABI_FILE_TYPE,IDIOM_RABI_FILE_TYPE};
static idiom_rabi_owner sentinel(void){return (idiom_rabi_owner){99,77,88,66};}
static void unchanged(idiom_rabi_owner h){assert(h.frame==99 && h.slot==77 && h.ticket==88 && h.generation==66);}
static void read_expected(idiom_rabi_owner h,int64_t expected){int64_t b=123;assert(idiom_rabi_file_read_byte(h,&b)==IDIOM_RABI_OK && b==expected);}
static void stale(idiom_rabi_owner h){int64_t b=123;assert(idiom_rabi_file_read_byte(h,&b)==IDIOM_RABI_INVALID && b==123);}
static int descriptors(void){int n=0;for(int fd=0;fd<128;fd++)if(fcntl(fd,F_GETFD)>=0)n++;return n;}
static void success(int behavior){
 idiom_rabi_frame caller=0,child=0;idiom_rabi_owner old,other,new_owner,result=sentinel();
 assert(idiom_rabi_open(types,2,&caller)==IDIOM_RABI_OK);
 assert(idiom_rabi_file_open(caller,1,"/dev/zero",&other)==IDIOM_RABI_OK);
 if(behavior){
  assert(idiom_rabi_file_open(caller,0,"/dev/zero",&old)==IDIOM_RABI_OK);
  idiom_rabi_arg arg={old,IDIOM_RABI_FILE_TYPE};
  fail_at=1;allocations=0;child=777;
  assert(idiom_rabi_enter_result(caller,&arg,1,types,2,0,IDIOM_RABI_FILE_TYPE,&child)==IDIOM_RABI_NOMEM && child==777);
  fail_at=0;read_expected(old,0);
  assert(idiom_rabi_enter_result(caller,&arg,1,types,2,0,IDIOM_RABI_FILE_TYPE,&child)==IDIOM_RABI_OK);
  stale(old);assert(idiom_rabi_get(child,0,IDIOM_RABI_FILE_TYPE,&new_owner)==IDIOM_RABI_OK);
  read_expected(new_owner,0);
  if(behavior==2){assert(idiom_rabi_file_close(new_owner)==IDIOM_RABI_OK);assert(idiom_rabi_file_open(child,0,"/dev/null",&new_owner)==IDIOM_RABI_OK);}
 }else{
  assert(idiom_rabi_enter_result(caller,NULL,0,types,2,0,IDIOM_RABI_FILE_TYPE,&child)==IDIOM_RABI_OK);
  new_owner=sentinel();fail_at=1;allocations=0;
  assert(idiom_rabi_file_open(child,0,"/dev/null",&new_owner)==IDIOM_RABI_NOMEM);unchanged(new_owner);fail_at=0;
  assert(idiom_rabi_get(child,0,IDIOM_RABI_FILE_TYPE,&new_owner)==IDIOM_RABI_INVALID);unchanged(new_owner);
  assert(idiom_rabi_file_open(child,0,"/dev/null",&new_owner)==IDIOM_RABI_OK);
 }
 idiom_rabi_owner temp=sentinel();assert(idiom_rabi_file_open(child,0,"/dev/zero",&temp)==IDIOM_RABI_BUSY);unchanged(temp);
 assert(idiom_rabi_return(new_owner,IDIOM_RABI_FILE_TYPE,caller,1,&result)==IDIOM_RABI_INVALID);unchanged(result);
 idiom_rabi_loan loan;assert(idiom_rabi_borrow_exclusive(new_owner,IDIOM_RABI_FILE_TYPE,&loan)==IDIOM_RABI_OK);
 assert(idiom_rabi_return(new_owner,IDIOM_RABI_FILE_TYPE,caller,0,&result)==IDIOM_RABI_BUSY);unchanged(result);
 assert(idiom_rabi_end_loan(loan,IDIOM_RABI_FILE_TYPE)==IDIOM_RABI_OK);
 assert(idiom_rabi_return(new_owner,IDIOM_RABI_FILE_TYPE,caller,0,&result)==IDIOM_RABI_OK);
 stale(new_owner);if(behavior)stale(old);
 read_expected(result,behavior==1?0:-1);read_expected(other,0);
 assert(idiom_rabi_file_close(result)==IDIOM_RABI_OK);stale(result);
 assert(idiom_rabi_finish(caller)==IDIOM_RABI_OK);
}
static void exceptional(int behavior){
 idiom_rabi_frame caller;idiom_rabi_owner other,old;
 assert(idiom_rabi_open(types,2,&caller)==IDIOM_RABI_OK);
 assert(idiom_rabi_file_open(caller,1,"/dev/zero",&other)==IDIOM_RABI_OK);
 if(behavior==2)assert(idiom_rabi_file_open(caller,0,"/dev/zero",&old)==IDIOM_RABI_OK);
 idiom_issue_push();
 if(setjmp(*idiom_issue_env())==0){
  idiom_rabi_frame child;idiom_rabi_owner h;
  idiom_rabi_arg arg={0};if(behavior==2)arg=(idiom_rabi_arg){old,IDIOM_RABI_FILE_TYPE};
  assert(idiom_rabi_enter_result(caller,behavior==2?&arg:NULL,behavior==2?1:0,types,2,0,IDIOM_RABI_FILE_TYPE,&child)==IDIOM_RABI_OK);
  if(behavior==0){(void)idiom_rabi_file_open(child,0,"/dev/null/missing",&h);abort();}
  if(behavior==1)assert(idiom_rabi_file_open(child,0,"/",&h)==IDIOM_RABI_OK);
  else assert(idiom_rabi_get(child,0,IDIOM_RABI_FILE_TYPE,&h)==IDIOM_RABI_OK);
  if(behavior==1){int64_t b;(void)idiom_rabi_file_read_byte(h,&b);abort();}
  idiom_rabi_raise("FileResourceFailure","after commitment");abort();
 }
 assert(!strcmp(idiom_issue_take("FileResourceFailure"),behavior==0?"cannot open file":behavior==1?"cannot read byte":"after commitment"));
 idiom_rabi_owner h=sentinel();assert(idiom_rabi_get(caller,0,IDIOM_RABI_FILE_TYPE,&h)==IDIOM_RABI_INVALID);unchanged(h);
 if(behavior==2)stale(old);
 read_expected(other,0);assert(idiom_rabi_finish(caller)==IDIOM_RABI_OK);
}
int main(void){int base=descriptors();for(int i=0;i<80;i++)for(int k=0;k<3;k++){success(k);exceptional(k);assert(descriptors()==base);}idiom_cleanup();puts("PASS 480 result-publication scenarios");return 0;}
