#include "idiom_shared_runtime.h"
#include <assert.h>
/* Deliberately link to the independently compiled Worker.o, not its source. */
extern int64_t idiom_e3d_export_6_Worker_compute(int64_t);
extern void idiom_e3d_export_6_Worker_fail(int64_t);
struct input { int64_t n; };
static void *worker(void *raw) {
    struct input *p=raw;
    assert(idiom_argument_count()==0);
    assert(idiom_e3d_export_6_Worker_compute(p->n)==p->n+300);
    idiom_issue_push();
    if (setjmp(*idiom_issue_env())==0) {
        idiom_e3d_export_6_Worker_fail(p->n); abort();
    } else { assert(idiom_issue_take_int("Worker::ScalarFault")==p->n); }
    /* The thread-specific destructor must free the shared-runtime context. */
    return NULL;
}
int main(void) {
    char *argv[]={"separate-stress","parent",NULL}; idiom_set_arguments(2,argv);
    const char *parent=idiom_alloc(7); memcpy((char*)parent,"parent",7);
    idiom_gc_root((void*)&parent,idiom_gc_trace_string);
    pthread_t threads[8]; struct input args[8];
    for(int i=0;i<8;++i) { args[i].n=i+1; assert(!pthread_create(&threads[i],NULL,worker,&args[i])); }
    for(int i=0;i<8;++i) assert(!pthread_join(threads[i],NULL));
    idiom_gc_collect(); assert(!strcmp(parent,"parent") && idiom_argument_count()==1);
    idiom_cleanup(); puts("PASS independent Worker object, shared runtime, eight isolated thread contexts and qualified recovery");
    return 0;
}
