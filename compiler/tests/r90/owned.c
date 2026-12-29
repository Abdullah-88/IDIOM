#include "owned_channel90.h"
#include "resource_tree89.h"
#include <assert.h>
static struct mailbox90 box;
static int count;
static void release_file(void *file){
    assert(!fclose(file));
    count++;
}
static struct message90 make_tree(void){
    struct tree89 *tree=calloc(1,sizeof *tree);
    struct node89 *node=push89(tree,NULL,fopen("/dev/null","r"),release_file);
    assert(node&&push89(tree,node,fopen("/dev/zero","r"),release_file));
    return (struct message90){7,tree,destroy89};
}
static void *write_trees(void *arg){
    (void)arg;
    for(int i=0;i<64;i++){
        struct message90 value=make_tree();
        assert(send90(&box,&value,NULL)==DELIVERED90&&!value.payload);
    }
    e6c_close(&box.queue);
    return NULL;
}
int main(void){
    assert(open90(&box,7,32));
    struct message90 m=make_tree(),out={0};
    m.family=6;
    assert(send90(&box,&m,NULL)==INVALID90&&m.payload);
    m.family=7;
    struct e6c_cancel_token token;
    assert(e6c_cancel_token_init(&token));
    e6c_cancel_request(&token);
    assert(send90(&box,&m,&token)==CANCELLED90&&m.payload);
    e6c_cancel_token_destroy(&token);
    pthread_t thread;
    assert(!pthread_create(&thread,NULL,write_trees,NULL));
    for(int i=0;i<40;i++){
        assert(receive90(&box,&out,NULL)==DELIVERED90);
        assert(receive90(&box,&out,NULL)==INVALID90);
        struct tree89 *tree=out.payload;
        assert(fgetc(tree->root->first->payload)==0);
        drop90(&out);
    }
    assert(!pthread_join(thread,NULL));
    assert(send90(&box,&m,NULL)==CLOSED90&&m.payload);
    drop90(&m);
    destroy_mailbox90(&box);
    assert(count==130);
    puts("PASS 65 resource trees, 130 file disposals, family mismatch, cancellation, closed send and queued cleanup");
}
