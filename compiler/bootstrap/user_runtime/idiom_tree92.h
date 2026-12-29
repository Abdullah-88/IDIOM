#ifndef IDIOM_TREE92_H
#define IDIOM_TREE92_H
#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
typedef struct Node92 Node92;
typedef struct {Node92 **items;size_t len,capacity;} Children92;
struct Node92 {FILE *payload;Children92 children;Node92 *prior;
#ifdef IDIOM_INTEGER_FIELDS
    int metadata[IDIOM_INTEGER_FIELDS];
#endif
#ifdef IDIOM_EXTRA_FILES
    Node92 *extra[IDIOM_EXTRA_FILES];
#endif
};
/* A frame owns the node arena. Parent links are non-owning indices into it.
   Each open file and each list backing allocation has exactly one disposer. */
typedef struct {Node92 *arena,*nodes[128];Children92 lists[128];} Frame92;
static int open92(Frame92 *f,int slot,const char *path){
    Node92 *node=calloc(1,sizeof *node);
    if(!node)return 0;
    node->payload=fopen(path,"rb");
    if(!node->payload){free(node);return 0;}
    node->prior=f->arena;f->arena=node;f->nodes[slot]=node;
    return 1;
}
static void build92(Frame92 *f,int slot,int file,int children){
    Node92 *node=f->nodes[file];f->nodes[file]=NULL;
    node->children=f->lists[children];f->lists[children]=(Children92){0};
    f->nodes[slot]=node;
}
static int push92(Frame92 *f,int list,int slot){
    Children92 *v=&f->lists[list];
    if(v->len==v->capacity){
        if(v->capacity>SIZE_MAX/2/sizeof(Node92 *))return 0;
        size_t cap=v->capacity?v->capacity*2:4;
        Node92 **next=realloc(v->items,cap*sizeof *next);
        if(!next)return 0;
        v->capacity=cap;v->items=next;
    }
    v->items[v->len++]=f->nodes[slot];f->nodes[slot]=NULL;
    return 1;
}
static void finish92(Frame92 *f){
    while(f->arena){
        Node92 *node=f->arena;f->arena=node->prior;
        fclose(node->payload);free(node->children.items);free(node);
    }
    for(int i=0;i<128;i++)free(f->lists[i].items);
}
#endif
