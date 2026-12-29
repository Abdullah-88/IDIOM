#ifndef IDIOM_TREE99_H
#define IDIOM_TREE99_H
#include <stdbool.h>
#include "resource_tree89.h"
/* Single writer. All updates to this tree must pass through the current
   savepoint. Each new payload must be uniquely owned. No disposer may
   re-enter the tree or raise an issue. Unchanged nodes retain their address. */
struct change99 {
    struct node89 *node;
    void *prior;
    idiom_rabi_disposer drop;
    struct change99 *next;
};
struct transaction99 {
    struct tree89 *tree;
    struct change99 *last;
    struct transaction99 *parent,*child;
};
static bool begin99(struct transaction99 *t,struct tree89 *tree,struct transaction99 *parent){
    if(!tree||!t||t->tree||(parent&&(parent->tree!=tree||parent->child)))return false;
    *t=(struct transaction99){tree,NULL,parent,NULL};
    if(parent)parent->child=t;
    return true;
}
/* Insert under target, or replace target's payload. On failure ownership
   remains with the caller. A NULL prior distinguishes a new insertion. */
static struct node89 *edit99(struct transaction99 *t,struct node89 *target,
        bool replace,void *owned,idiom_rabi_disposer dispose){
    if(!t||!t->tree||t->child||!owned||!dispose||(replace&&!target)||
       (target&&(target->tree!=t->tree||target->payload==owned)))return NULL;
    struct change99 *c=calloc(1,sizeof *c);
    if(!c)return NULL;
    if(replace){
        c->node=target;c->prior=target->payload;c->drop=target->drop;
        target->payload=owned;target->drop=dispose;
    }else{
        c->node=push89(t->tree,target,owned,dispose);
        if(!c->node){free(c);return NULL;}
    }
    c->next=t->last;t->last=c;
    return c->node;
}
static bool finish99(struct transaction99 *t,bool commit){
    if(!t||!t->tree||t->child)return false;
    struct transaction99 *parent=t->parent;
    if(parent)parent->child=NULL;
    if(commit&&parent&&t->last){
        struct change99 *tail=t->last;
        while(tail->next)tail=tail->next;
        tail->next=parent->last;parent->last=t->last;t->last=NULL;
    }
    while(t->last){
        struct change99 *c=t->last;
        t->last=c->next;
        struct node89 *n=c->node;
        if(commit){
            if(c->prior)c->drop(c->prior);
        }else{
            n->drop(n->payload);
            if(c->prior){n->payload=c->prior;n->drop=c->drop;}
            else{
                if(n->parent)n->parent->first=n->next;
                else t->tree->root=NULL;
                free(n);
            }
        }
        free(c);
    }
    *t=(struct transaction99){0};
    return true;
}
#endif
