#include "group102.h"
#include "locks102.h"
#include <assert.h>
#include <stdio.h>
static int log102[10],count;
static void record(void *p){log102[count++]=*(int*)p;free(p);}
static void record_other(void *p){log102[count++]=-*(int*)p;free(p);}
static int *box(int x){int *p=malloc(sizeof *p);assert(p);*p=x;return p;}
int main(void){
    struct tree89 *a=calloc(1,sizeof *a),*b=calloc(1,sizeof *b);
    struct family102 f[]={{1,a},{2,b}};
    struct group102 g={0},inner={0};
    assert(begin_group102(&g,f,2));
    struct node89 *root=edit_group102(&g,0,1,NULL,false,box(1),record);
    assert(root&&finish_group102(&g,true));
    assert(begin_group102(&g,f,2));
    assert(edit_group102(&g,0,1,root,true,box(2),record));
    assert(save_group102(&g,&inner));
    assert(!finish_group102(&g,true));
    int *p=box(3);
    assert(!edit_group102(&inner,1,1,NULL,false,p,record));
    assert(edit_group102(&inner,1,2,NULL,false,p,record_other));
    assert(edit_group102(&inner,0,1,root,false,box(4),record));
    assert(finish_group102(&inner,true)&&!count);
    assert(finish_group102(&g,false)&&count==3);
    assert(log102[0]==4&&log102[1]==-3&&log102[2]==2);
    assert(!b->root&&!root->first&&*(int*)root->payload==1);
    destroy89(a);destroy89(b);assert(count==4);
    struct bank96 bank;
    assert(!init_bank96(&bank)&&!resize_bank96(&bank,10001));
    struct request96 r[]={{0,false},{10000,true},{1,false}};
    struct alternative102 sets[]={{r,2},{r+1,2}};
    struct lease96 *one=NULL,*two=NULL,*extra=NULL;
    size_t cursor=0,index=0;
    assert(!choose_locks102(&bank,sets,2,&cursor,&index,&one)&&index==0);
    cursor=0;
    assert(!choose_locks102(&bank,sets,2,&cursor,&index,&two)&&index==1);
    assert(choose_locks102(&bank,sets,2,&cursor,&index,&extra)==EBUSY&&!extra);
    assert(resize_bank96(&bank,3)==EBUSY);
    assert(!release96(&bank,&one)&&!release96(&bank,&two));
    r[2].index=10001;
    assert(choose_locks102(&bank,sets,2,&cursor,&index,&extra)==ERANGE&&!extra);
    assert(!destroy_bank96(&bank));
    puts("PASS mixed-family rollback, nested promotion and runtime lock selection");
}
