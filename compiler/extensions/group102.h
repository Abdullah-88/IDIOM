#ifndef IDIOM_GROUP102_H
#define IDIOM_GROUP102_H
#include "tree99.h"
/* One exclusive writer, disjoint stable tree roots. Callers supply unique
   payloads and nonthrowing disposers. Interleave changes in a single undo
   log so that rollback follows reverse program order across families. */
struct family102 { idiom_rabi_type type; struct tree89 *tree; };
struct group102 {
    struct family102 *members;
    size_t count;
    struct group102 *parent,*child;
    struct change99 *last;
};
static bool begin_group102(struct group102 *g,const struct family102 *members,size_t n){
    if(!g||g->members||!members||!n||n>SIZE_MAX/sizeof *members)return false;
    for(size_t i=0;i<n;i++){
        if(!members[i].type||!members[i].tree)return false;
        for(size_t j=0;j<i;j++)if(members[i].tree==members[j].tree)return false;
    }
    struct family102 *copy=malloc(n*sizeof *copy);
    if(!copy)return false;
    for(size_t i=0;i<n;i++)copy[i]=members[i];
    *g=(struct group102){.members=copy,.count=n};
    return true;
}
static bool save_group102(struct group102 *parent,struct group102 *child){
    if(!parent||!parent->members||parent->child||!child||child->members)return false;
    *child=(struct group102){.members=parent->members,.count=parent->count,.parent=parent};
    parent->child=child;
    return true;
}
static struct node89 *edit_group102(struct group102 *g,size_t index,idiom_rabi_type type,
        struct node89 *target,bool replace,void *owned,idiom_rabi_disposer dispose){
    if(!g||!g->members||g->child||index>=g->count||type!=g->members[index].type)return NULL;
    struct transaction99 t={.tree=g->members[index].tree,.last=g->last};
    struct node89 *node=edit99(&t,target,replace,owned,dispose);
    g->last=t.last;
    return node;
}
static bool finish_group102(struct group102 *g,bool commit){
    if(!g||!g->members||g->child)return false;
    if(commit&&g->parent){
        struct change99 **tail=&g->last;
        while(*tail)tail=&(*tail)->next;
        *tail=g->parent->last;g->parent->last=g->last;
    }else{
        while(g->last){
            struct change99 *item=g->last;
            g->last=item->next;item->next=NULL;
            struct transaction99 t={.tree=item->node->tree,.last=item};
            finish99(&t,commit);
        }
    }
    if(g->parent)g->parent->child=NULL;
    else free(g->members);
    *g=(struct group102){0};
    return true;
}
#endif
