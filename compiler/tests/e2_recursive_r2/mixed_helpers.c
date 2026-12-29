/* Exercise generated mixed recursive helpers, not a substitute layout. */
#define main idiom_generated_main
#include TREE_GENERATED_C
#undef main
#include <assert.h>
static size_t heap_count(void) { size_t n=0; for (idiom_heap_node *p=idiom_heap;p;p=p->next) ++n; return n; }
static idiom_record_Tree leaf(int64_t n) {
    idiom_record_Tree r={0};
    char *text=idiom_alloc(12); strcpy(text,"retained");
    r.f_meta.f_labels=idiom_list_str_single(text);
    r.f_meta.f_number=n;
    r.f_numbers=idiom_list_list_int_single(idiom_list_int_single(n));
    return r;
}
static void trial(size_t depth) {
    idiom_gc_root_node *mark=idiom_gc_root_mark();
    idiom_record_Tree a=leaf(0);
    for(size_t i=1;i<=depth;i++) { idiom_record_Tree *p=idiom_alloc(sizeof *p); *p=a; a=leaf((int64_t)i); a.f_children=(idiom_list_rec_Tree){p,1,1}; }
    idiom_gc_root(&a,idiom_gc_trace_record_Tree);
    idiom_record_Tree b=idiom_record_Tree_copy(a); idiom_gc_root(&b,idiom_gc_trace_record_Tree);
    idiom_gc_collect();
    idiom_record_Tree *x=&a,*y=&b;
    for(size_t i=depth;;--i) {
        assert(x->f_meta.f_number==(int64_t)i && y->f_meta.f_number==(int64_t)i);
        assert(x->f_meta.f_labels.data!=y->f_meta.f_labels.data);
        assert(!strcmp(y->f_meta.f_labels.data[0],"retained"));
        assert(x->f_numbers.data!=y->f_numbers.data && x->f_numbers.data[0].data!=y->f_numbers.data[0].data);
        y->f_numbers.data[0].data[0]=99; assert(x->f_numbers.data[0].data[0]==(int64_t)i);
        if(!i) break;
        assert(x->f_children.data!=y->f_children.data);
        x=x->f_children.data; y=y->f_children.data;
    }
    idiom_gc_root_restore(mark); idiom_gc_collect(); assert(heap_count()==0);
}
int main(void) { trial(0);trial(1);trial(40);trial(4096);trial(16384); idiom_cleanup(); puts("PASS 5 mixed recursive helper trials"); return 0; }
