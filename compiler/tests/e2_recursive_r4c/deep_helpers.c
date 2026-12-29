/* Use compiler-emitted layout and worklists, not a replacement implementation. */
#define main idiom_generated_main
#include FAMILY_GENERATED_C
#undef main
#include <assert.h>
static size_t heap_count(void) { size_t n=0; for (idiom_heap_node *p=idiom_heap;p;p=p->next) ++n; return n; }
static const char *label(int64_t v) { char buf[64]; int n=snprintf(buf,sizeof buf,"node-%" PRId64,v); assert(n>0 && (size_t)n<sizeof buf); char *p=idiom_alloc((size_t)n+1); memcpy(p,buf,(size_t)n+1); return p; }
static idiom_record_A chain(size_t depth) {
    idiom_record_A a={.f_value=0,.f_label=label(0)};
    for(size_t i=1;i<=depth;++i) {
        idiom_record_B *p=idiom_alloc(sizeof *p);
        *p=(idiom_record_B){.f_other=a,.f_numbers=idiom_list_list_int_single(idiom_list_int_single((int64_t)i))};
        idiom_list_rec_B *q=idiom_alloc(sizeof *q); *q=(idiom_list_rec_B){p,1,1};
        idiom_list_list_rec_B *r=idiom_alloc(sizeof *r); *r=(idiom_list_list_rec_B){q,1,1};
        a=(idiom_record_A){.f_value=(int64_t)i,.f_label=label((int64_t)i),.f_branches={r,1,1}};
    }
    return a;
}
static void trial(size_t depth) {
    idiom_gc_root_node *mark=idiom_gc_root_mark();
    idiom_record_A a=chain(depth); idiom_gc_root(&a,idiom_gc_trace_record_A);
    idiom_record_A b=idiom_record_A_copy(a); idiom_gc_root(&b,idiom_gc_trace_record_A);
    idiom_gc_collect();
    idiom_record_A *x=&a,*y=&b;
    for(size_t i=depth;;--i) {
        assert(x->f_value==(int64_t)i && y->f_value==(int64_t)i && !strcmp(x->f_label,y->f_label));
        if(!i) break;
        assert(x->f_branches.len==1 && y->f_branches.len==1 && x->f_branches.data!=y->f_branches.data);
        idiom_list_list_rec_B *m=x->f_branches.data,*n=y->f_branches.data;
        assert(m->len==1 && n->len==1 && m->data!=n->data);
        idiom_list_rec_B *l=m->data,*r=n->data; assert(l->len==1 && r->len==1 && l->data!=r->data);
        idiom_record_B *p=l->data,*q=r->data;
        assert(p->f_numbers.data!=q->f_numbers.data && p->f_numbers.data[0].data!=q->f_numbers.data[0].data);
        q->f_numbers.data[0].data[0]=99; assert(p->f_numbers.data[0].data[0]==(int64_t)i);
        x=&p->f_other; y=&q->f_other;
    }
    y->f_value=99; y->f_label=label(99); idiom_gc_collect();
    assert(x->f_value==0 && y->f_value==99 && !strcmp(x->f_label,"node-0") && !strcmp(y->f_label,"node-99"));
    idiom_gc_root_restore(mark); idiom_gc_collect(); assert(heap_count()==0);
}
static void views(void) {
    idiom_gc_root_node *mark=idiom_gc_root_mark();
    idiom_list_list_rec_B *p=idiom_alloc(2*sizeof *p);
    p[0]=chain(1).f_branches.data[0];p[1]=chain(6).f_branches.data[0];
    idiom_record_A long_view={.f_branches={p,2,2}}, short_view={.f_branches={p,1,2}};
    idiom_gc_root(&long_view,idiom_gc_trace_record_A);idiom_gc_root(&short_view,idiom_gc_trace_record_A);
    idiom_gc_collect();
    idiom_record_A *x=&long_view.f_branches.data[1].data[0].data[0].f_other;
    for(size_t i=5;i;i--) {assert(x->f_value==(int64_t)i);x=&x->f_branches.data[0].data[0].data[0].f_other;}
    assert(x->f_value==0 && !strcmp(x->f_label,"node-0"));
    idiom_gc_root_restore(mark);idiom_gc_collect();assert(heap_count()==0);
}
static void wide(void) {
    idiom_gc_root_node *mark=idiom_gc_root_mark();
    idiom_record_A a=chain(0); idiom_gc_root(&a,idiom_gc_trace_record_A);
    for(size_t i=0;i<100;++i) {
        idiom_record_B v={.f_other=chain(3)};v.f_other.f_value=(int64_t)i;
        idiom_list_list_rec_B inner=idiom_list_list_rec_B_single(idiom_list_rec_B_single(v));
        idiom_list_list_list_rec_B_append(&a.f_branches,inner);
    }
    idiom_record_A b=idiom_record_A_copy(a); idiom_gc_root(&b,idiom_gc_trace_record_A); idiom_gc_collect();
    assert(a.f_branches.len==100 && b.f_branches.len==100 && a.f_branches.data!=b.f_branches.data);
    for(size_t i=0;i<100;++i)assert(b.f_branches.data[i].data[0].data[0].f_other.f_value==(int64_t)i);
    idiom_gc_root_restore(mark);idiom_gc_collect();assert(heap_count()==0);
}
int main(void) {for(size_t i=0;i<40;i++)trial(i);trial(4096);trial(16384);wide();views();idiom_cleanup();puts("PASS 44 nested recursive helper controls");return 0;}
