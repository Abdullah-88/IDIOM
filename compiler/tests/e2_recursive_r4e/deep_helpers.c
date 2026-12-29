/* Actual generated mixed generic specialization; no substitute walker. */
#define main idiom_generated_main
#include FAMILY_GENERATED_C
#undef main
#include <assert.h>
typedef idiom_record_A__mono__integer A;
typedef idiom_record_B__mono__integer B;
static size_t heap_count(void){size_t n=0;for(idiom_heap_node *p=idiom_heap;p;p=p->next)++n;return n;}
static A chain(size_t depth){A a={.f_value=0};for(size_t i=1;i<=depth;++i){B *p=idiom_alloc(sizeof *p);*p=(B){.f_parent=a};a=(A){.f_value=(int64_t)i,.f_children={p,1,1}};}return a;}
static void trial(size_t depth){idiom_gc_root_node *mark=idiom_gc_root_mark();A a=chain(depth);idiom_gc_root(&a,idiom_gc_trace_record_A__mono__integer);A b=idiom_record_A__mono__integer_copy(a);idiom_gc_root(&b,idiom_gc_trace_record_A__mono__integer);idiom_gc_collect();A *x=&a,*y=&b;for(size_t i=depth;;--i){assert(x->f_value==(int64_t)i && y->f_value==(int64_t)i);if(!i)break;assert(x->f_children.len==1 && y->f_children.len==1 && x->f_children.data!=y->f_children.data);x=&x->f_children.data[0].f_parent;y=&y->f_children.data[0].f_parent;}y->f_value=99;assert(x->f_value==0);idiom_gc_root_restore(mark);idiom_gc_collect();assert(heap_count()==0);}
static void shared(void){idiom_gc_root_node *mark=idiom_gc_root_mark();B *p=idiom_alloc(2*sizeof *p);p[0]=(B){.f_parent=chain(0)};p[1]=(B){.f_parent=chain(8)};A long_view={.f_children={p,2,2}},short_view={.f_children={p,1,2}};idiom_gc_root(&long_view,idiom_gc_trace_record_A__mono__integer);idiom_gc_root(&short_view,idiom_gc_trace_record_A__mono__integer);idiom_gc_collect();A *x=&long_view.f_children.data[1].f_parent;for(size_t i=8;i;i--){assert(x->f_value==(int64_t)i);x=&x->f_children.data[0].f_parent;}assert(x->f_value==0);idiom_gc_root_restore(mark);idiom_gc_collect();assert(heap_count()==0);}
int main(void){for(size_t i=0;i<40;++i)trial(i);trial(4096);trial(16384);shared();idiom_cleanup();puts("PASS 43 generic family helper controls");return 0;}
