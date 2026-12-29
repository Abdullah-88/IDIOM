#ifndef IDIOM_SELECT99_H
#define IDIOM_SELECT99_H
#include "events96.h"
/* Borrow descriptors until return. The resolver worker signals a completion
   descriptor after publishing its result. The caller retains all results. */
enum kind99 { NETWORK99, DNS99, PROCESS99, CHANNEL99 };
struct source99 { enum kind99 kind; int fd; short interest; };
struct event99 { size_t index; enum kind99 kind; short flags; };
static int select99(const struct source99 *sources,size_t count,int cancel,
                    int millis,size_t *cursor,struct event99 *event){
    if(!sources||!count||count>=INT32_MAX||!cursor||!event||
       count>=SIZE_MAX/sizeof(struct pollfd)){errno=EINVAL;return -1;}
    struct pollfd *p=calloc(count+1,sizeof *p);
    if(!p)return -1;
    for(size_t j=0;j<count;j++){
        struct source99 s=sources[j];
        if((unsigned)s.kind>CHANNEL99||s.fd<0||s.fd==cancel||
           !s.interest||(s.interest&~(POLLIN|POLLOUT))||
           ((s.kind==DNS99||s.kind==CHANNEL99)&&s.interest!=POLLIN)){
            free(p);errno=EINVAL;return -1;
        }
        p[j]=(struct pollfd){s.fd,s.interest,0};
    }
    int rc=wait96(p,count,cancel,millis);
    if(rc>0){
        for(size_t j=0;j<count;j++)if(p[j].revents&POLLNVAL){
            free(p);errno=EBADF;return -1;
        }
        size_t i=*cursor%count;
        while(!p[i].revents)i=(i+1)%count;
        *event=(struct event99){i,sources[i].kind,p[i].revents};
        *cursor=(i+1)%count;
        rc=1;
    }
    int saved=errno;free(p);errno=saved;return rc;
}
#endif
