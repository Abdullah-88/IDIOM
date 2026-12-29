#ifndef IDIOM_ASYNC78_H
#define IDIOM_ASYNC78_H
#include "idiom_stage0_runtime.h"
#include "idiom_dial.h"
static struct idiom_dial probes85[32];
/* Storage survives a jump out of the generated attempt. */
static struct idiom_dns_request *requests78[32];
static uint64_t children78[32];
#include <fcntl.h>
#include <unistd.h>
/* Zero means no pipe. Keep descriptors across checked failure jumps. */
#include <poll.h>
#include "idiom_wait97.h"
#include <sys/socket.h>
static int input82[32],output80[32];
static void close_input82(int slot){
    if(input82[slot])close(input82[slot]-1);
    input82[slot]=0;
}
static void pump82(int slot,const char *data,bool read_once,int timeout){
    struct timespec start;
    if(clock_gettime(CLOCK_MONOTONIC,&start))goto fail;
    size_t remaining=data?strlen(data):0;
    while(remaining||read_once){
        struct pollfd io[3]={{output80[slot]-1,POLLIN,0},{remaining?input82[slot]-1:-1,POLLOUT,0}};
        struct timespec now;
        if(clock_gettime(CLOCK_MONOTONIC,&now))goto fail;
        long long left=timeout-((now.tv_sec-start.tv_sec)*1000000000LL+now.tv_nsec-start.tv_nsec)/1000000;
        if(left<=0)idiom_issue_raise("ProcessFailure","process I/O timeout");
        int ready=wait96(io,2,-1,(int)left);
        if(!ready)idiom_issue_raise("ProcessFailure","process I/O timeout");
        if(ready<0&&errno==EINTR)continue;
        if(ready<=0)goto fail;
        if(io[0].revents){
            unsigned char bytes[8192];
            ssize_t got=read(io[0].fd,bytes,sizeof bytes);
            if(got<0&&errno==EINTR)continue;
            if(got<0)goto fail;
            if(!got){
                close(io[0].fd);output80[slot]=0;
                if(read_once)goto fail;
            }else if(fwrite(bytes,1,(size_t)got,stdout)!=(size_t)got||fflush(stdout))goto fail;
            if(read_once)return;
        }
        if(io[1].revents){
            ssize_t sent=send(io[1].fd,data,remaining,MSG_NOSIGNAL|MSG_DONTWAIT);
            if(sent<0&&(errno==EINTR||errno==EAGAIN))continue;
            if(sent<=0)goto fail;
            data+=sent;remaining-=(size_t)sent;
        }
    }
    return;
fail:
    idiom_issue_raise("ProcessFailure","interactive process I/O failed");
}
static void discard80(int slot){
    close_input82(slot);
    if(output80[slot])close(output80[slot]-1);
    output80[slot]=0;
}
static const char *argument80(int64_t n){
    if(n<0||n>=idiom_argument_count()){
        idiom_issue_raise("ProcessFailure","missing process argument");
        return "";
    }
    return idiom_argument(n);
}
static uint64_t capture81(int slot,const char *input,bool interactive,idiom_list_str args){
    /* Stage finite input independently of the output pipe so a child
       writing before reading cannot deadlock the spawning thread. */
    int pair[2]={-1,-1};
    FILE *in=NULL;
    if(interactive){
        if(socketpair(AF_UNIX,SOCK_STREAM,0,pair))goto failed;
        for(int i=0;i<2;i++)if(pair[i]<=2||fcntl(pair[i],F_SETFD,FD_CLOEXEC)<0)goto failed;
    }
    if(input){
        in=tmpfile();
        if(!in||fileno(in)<=2||fcntl(fileno(in),F_SETFD,FD_CLOEXEC)<0||
           fwrite(input,1,strlen(input),in)!=strlen(input)||fseek(in,0,SEEK_SET))goto failed;
    }
    int pipes[2];
    if(pipe(pipes))goto failed;
    if(pipes[0]<=2||pipes[1]<=2||fcntl(pipes[0],F_SETFD,FD_CLOEXEC)<0||
       fcntl(pipes[1],F_SETFD,FD_CLOEXEC)<0)goto close_both;
    posix_spawn_file_actions_t actions;
    if(posix_spawn_file_actions_init(&actions))goto close_both;
    struct idiom_resource *r=calloc(1,sizeof *r);
    struct idiom_process_resource *p=calloc(1,sizeof *p);
    char *argv[34]={0};
    if(!r||!p||args.len<1||args.len>33||
       posix_spawn_file_actions_adddup2(&actions,pipes[1],STDOUT_FILENO))goto undo;
    for(size_t i=0;i<args.len;i++)argv[i]=(char *)args.data[i];
    p->ticket=idiom_ticket_new();
    if(interactive&&posix_spawn_file_actions_adddup2(&actions,pair[1],STDIN_FILENO))goto undo;
    if(in&&posix_spawn_file_actions_adddup2(&actions,fileno(in),STDIN_FILENO))goto undo;
    if(posix_spawn(&p->pid,argv[0],&actions,NULL,argv,environ))goto undo;
    posix_spawn_file_actions_destroy(&actions);
    if(in)fclose(in);
    if(interactive){close(pair[1]);input82[slot]=pair[0]+1;}
    close(pipes[1]);
    output80[slot]=pipes[0]+1;
    struct idiom_runtime_context *ctx=idiom_context_current();
    r->dispose=idiom_process_dispose;r->value=p;r->next=ctx->resources;ctx->resources=r;
    return p->ticket;
undo:
    free(p);free(r);posix_spawn_file_actions_destroy(&actions);
close_both:
    close(pipes[0]);close(pipes[1]);
failed:
    if(pair[0]>=0)close(pair[0]);
    if(pair[1]>=0)close(pair[1]);
    if(in)fclose(in);
    idiom_issue_raise("ProcessFailure","cannot start process");return 0;
}
#if defined(__linux__)
#include <sys/syscall.h>
extern long syscall(long,...);
#endif
static long long clock84(void){
    struct timespec ts;
    if(clock_gettime(CLOCK_MONOTONIC,&ts))idiom_issue_raise("ProcessFailure","clock unavailable");
    return ts.tv_sec*1000LL+ts.tv_nsec/1000000;
}
static int ready84(int fd,long long deadline){
    struct pollfd p={fd,POLLIN,0};
    for(;;){
        long long left=deadline?deadline-clock84():-1;
        if(deadline&&left<=0)return 0;
        int result=wait_one97(&p,(int)left);
        if(result<0&&errno==EINTR)continue;
        return result;
    }
}
static void finish80(int slot,bool cancel,int timeout){
    long long deadline=timeout?clock84()+timeout:0;
    close_input82(slot);
    if(cancel){
        discard80(slot);
        (void)idiom_process_cancel_scoped(children78[slot]);
        return;
    }
    if(output80[slot]){
        unsigned char buf[8192];
        for(;;){
            if(deadline&&ready84(output80[slot]-1,deadline)<=0)
                idiom_issue_raise("ProcessFailure","process timeout");
            ssize_t n=read(output80[slot]-1,buf,sizeof buf);
            if(n<0&&errno==EINTR)continue;
            if(!n)break;
            if(n<0||fwrite(buf,1,(size_t)n,stdout)!=(size_t)n||fflush(stdout))
                idiom_issue_raise("ProcessFailure","cannot forward child output");
        }
        discard80(slot);
    }
    if(deadline){
        pid_t pid=idiom_process_lookup(children78[slot])->pid;
        int fd=-1;
#ifdef SYS_pidfd_open
        fd=(int)syscall(SYS_pidfd_open,pid,0);
#endif
        if(fd>=0){
            int rc=ready84(fd,deadline);close(fd);
            if(rc<=0)idiom_issue_raise("ProcessFailure","process timeout");
        }else for(;;){
            siginfo_t info={0};
            if(waitid(P_PID,(id_t)pid,&info,WEXITED|WNOHANG|WNOWAIT)&&errno!=EINTR)
                idiom_issue_raise("ProcessFailure","process wait failed");
            if(info.si_pid==pid)break;
            if(clock84()>=deadline)idiom_issue_raise("ProcessFailure","process timeout");
            poll(NULL,0,1);
        }
    }
    if(idiom_process_wait_scoped(children78[slot]))idiom_issue_raise("ProcessFailure","child failed");
}
#include <netinet/in.h>
/* One owner per request. Store descriptors plus one so zero means empty. */
static struct tcp86_state {int fd;const char *bytes;size_t remaining;} tcp86[32];
/* Only the owner touches active. The thread owns the reply until join.
 * shutdown wakes a blocked poll without recycling the descriptor. */
struct transfer89 {
    pthread_t thread;
    int fd;
    long long deadline;
    const char *hex,*error;
    unsigned char *raw;size_t length;
    unsigned char *reply;
    size_t size;
    bool active;
    int ready94[2];
};
static struct transfer89 transfers89[32];
static void *run89(void *ptr){
    struct transfer89 *t=ptr;
    const char *hex=t->hex;
    size_t left=hex?strlen(hex):t->length,done=0;
    while(left||done<t->size){
        struct timespec ts;if(clock_gettime(CLOCK_MONOTONIC,&ts)){t->error="clock unavailable";break;}
        long long ms=t->deadline-(ts.tv_sec*1000LL+ts.tv_nsec/1000000);
        if(ms<=0){t->error="exchange timeout";break;}
        struct pollfd p={t->fd,(left?POLLOUT:0)|(done<t->size?POLLIN:0),0};
        int rc=wait_one97(&p,(int)ms);
        if(rc<0&&errno==EINTR)continue;
        if(rc<=0){t->error=rc?"exchange poll failed":"exchange timeout";break;}
        if(done<t->size&&(p.revents&(POLLIN|POLLHUP|POLLERR|POLLNVAL))){
            ssize_t n=recv(t->fd,t->reply+done,t->size-done,MSG_DONTWAIT);
            if(n>0)done+=(size_t)n;
            else if(!n||(errno!=EAGAIN&&errno!=EWOULDBLOCK&&errno!=EINTR)){t->error="stream closed";break;}
        }
        if(left&&(p.revents&(POLLOUT|POLLHUP|POLLERR|POLLNVAL))){
            unsigned char buf[4096];
            size_t len=hex?left/2:left;if(len>sizeof buf)len=sizeof buf;
            if(!hex)memcpy(buf,t->raw+t->length-left,len);else
            for(size_t k=0;k<len;k++){
                char pair[]={hex[2*k],hex[2*k+1],0};
                buf[k]=(unsigned char)strtoul(pair,NULL,16);
            }
            ssize_t n=send(t->fd,buf,len,MSG_DONTWAIT|MSG_NOSIGNAL);
            if(n>0){if(hex){hex+=2*n;left-=2*n;}else left-=n;}
            else if(!n||(errno!=EAGAIN&&errno!=EWOULDBLOCK&&errno!=EINTR)){t->error="stream closed";break;}
        }
    }
    /* One notification per exchange. The owner keeps both descriptors
       open until join, including during cancellation and failure unwind. */
    ssize_t signalled;
    do { signalled=write(t->ready94[1],"!",1); } while(signalled<0&&errno==EINTR);
    return NULL;
}
struct result90 { unsigned char *bytes;size_t size; };
static struct result90 results90[32];
#ifdef IDIOM_INBOX101
#include "events96.h"
static struct queue96 inbox101[32];
static size_t opened101;
static inline void open101(size_t cap){
    if(opened101>=32||!open96(&inbox101[opened101],101))
        idiom_issue_raise("ProcessFailure","channel creation failed");
    inbox101[opened101++].limit=cap;
}
static inline void send101(int i,int value){
    int *p=malloc(sizeof *p);
    if(!p)idiom_issue_raise("ProcessFailure","channel allocation failed");
    *p=value;
    struct message90 m={101,p,free};
    enum delivery90 status=send96(&inbox101[i],&m);
    if(status!=DELIVERED90){
        free(p);idiom_issue_raise("ProcessFailure",status==BUSY90?"channel full":"channel send failed");
    }
}
static inline int receive101(int i){
    struct message90 m={0};
    if(take96(&inbox101[i],&m)!=DELIVERED90)
        idiom_issue_raise("ProcessFailure","channel empty");
    int value=*(int*)m.payload;drop90(&m);return value;
}
static size_t cursor102;
static inline int receive_any102(const int *indices,size_t count){
    struct queue96 *inputs[32];
    for(size_t i=0;i<count;i++)inputs[i]=&inbox101[indices[i]];
    struct message90 m={0};
    size_t selected;
    enum delivery90 rc=select_take102(inputs,count,-1,0,&cursor102,&selected,&m);
    if(rc!=DELIVERED90)idiom_issue_raise("ProcessFailure",rc==BUSY90?"channel empty":"channel selection failed");
    int value=*(int*)m.payload;
    drop90(&m);
    return value;
}
#endif
static void clear90(void){
#ifdef IDIOM_INBOX101
    cursor102=0;
    while(opened101)destroy96(&inbox101[--opened101]);
#endif
    for(int i=0;i<32;i++){
        free(results90[i].bytes);
        results90[i]=(struct result90){0};
    }
}
static void take90(int slot,int dest){
    struct transfer89 *t=&transfers89[slot];
    if(!t->active||results90[dest].bytes)abort();
    if(pthread_join(t->thread,NULL))abort();
    close(t->ready94[0]);close(t->ready94[1]);
    free(t->raw);
    const char *error=t->error;
    if(error)free(t->reply);
    else results90[dest]=(struct result90){t->reply,t->size};
    *t=(struct transfer89){0};
    if(error)idiom_issue_raise("ProcessFailure",error);
}
static struct result90 piece92(struct result90 a,struct result90 b,size_t start,size_t width){
    if(start>a.size||width>a.size-start||width+b.size>8388608)
        idiom_issue_raise("ProcessFailure","invalid byte range");
    unsigned char *data=malloc(width+b.size+1);
    if(!data)idiom_issue_raise("ProcessFailure","byte allocation failed");
    memcpy(data,a.bytes+start,width);
    if(b.size)memcpy(data+width,b.bytes,b.size);
    return (struct result90){data,width+b.size};
}
static void compose91(int dest,int left,int right,size_t start,size_t width){
    struct result90 a=results90[left],b={0};
    if(right>=0){b=results90[right];width=a.size;}
    results90[dest]=piece92(a,b,start,width);
}
static void display90(int slot,int mode,size_t offset){
    struct result90 result=results90[slot];
    if(mode==2&&offset>=result.size)idiom_issue_raise("ProcessFailure","byte index out of bounds");
    if(mode==1)printf("%zu\n",result.size);
    else if(mode==2)printf("%u\n",(unsigned)result.bytes[offset]);
    else if(fwrite(result.bytes,1,result.size,stdout)!=result.size)idiom_issue_raise("ProcessFailure","stream output failed");
    if(fflush(stdout))idiom_issue_raise("ProcessFailure","stream output failed");
}
static void collect89(int slot,bool cancel){
    struct transfer89 *t=transfers89+slot;
    if(!t->active)return;
    if(cancel)shutdown(t->fd,SHUT_RDWR);
    if(pthread_join(t->thread,NULL))abort();
    close(t->ready94[0]);close(t->ready94[1]);
    free(t->raw);
    const char *error=t->error;
    if(!cancel&&!error&&(fwrite(t->reply,1,t->size,stdout)!=t->size||fflush(stdout)))error="stream output failed";
    free(t->reply);*t=(struct transfer89){0};
    if(!cancel&&error)idiom_issue_raise("ProcessFailure",error);
}
static void end86(int i){
    collect89(i,true);
    if(probes85[i].active)idiom_dial_cancel(&probes85[i]);
    if(tcp86[i].fd)close(tcp86[i].fd-1);
    tcp86[i]=(struct tcp86_state){0};
}
static inline void first98(uint32_t mask,int timeout,int dest){
    struct pollfd fds[33];int slots[32],n=0;
    for(int i=0;i<32;i++)if(mask&(UINT32_C(1)<<i)){
        slots[n]=i;fds[n++]=(struct pollfd){transfers89[i].ready94[0],POLLIN,0};
    }
    int ready=wait96(fds,n,-1,timeout);
    if(ready<=0)idiom_issue_raise("ProcessFailure",ready?"exchange selection failed":"exchange selection timeout");
    int winner=-1;
    for(int j=0;j<n;j++)if(fds[j].revents){winner=slots[j];break;}
    if(winner<0)idiom_issue_raise("ProcessFailure","no completed exchange");
    take90(winner,dest);
    for(int j=0;j<n;j++)end86(slots[j]);
}
static void start86(int slot,const char *host,const char *port,const char *payload){
    if(host){
        tcp86[slot].bytes=payload;
        tcp86[slot].remaining=payload?strlen(payload):0;
        if(idiom_dial_begin(&probes85[slot],host,port))
            idiom_issue_raise("ProcessFailure","cannot start connection");
        return;
    }
    int fd=socket(AF_INET,SOCK_STREAM|SOCK_NONBLOCK|SOCK_CLOEXEC,0);
    if(fd<0)idiom_issue_raise("ProcessFailure","cannot create listener");
    tcp86[slot].fd=fd+1;
    struct sockaddr_in addr={.sin_family=AF_INET,.sin_port=htons((uint16_t)atoi(port)),.sin_addr={htonl(INADDR_LOOPBACK)}};
    if(bind(fd,(struct sockaddr*)&addr,sizeof(addr))||listen(fd,1))
        idiom_issue_raise("ProcessFailure","cannot start listener");
}
static int progress86(int slot,char mode){
    struct tcp86_state *t=&tcp86[slot];
    if(!t->fd){
        int fd=-1,rc=idiom_dial_poll(&probes85[slot],&fd);
        if(rc==EINPROGRESS)return 0;
        if(rc)idiom_issue_raise("ProcessFailure","connection failed");
        t->fd=fd+1;
        if(mode=='X')return 1;
        if(mode=='R'||(mode=='W'&&t->remaining))return 0;
    }else if(mode=='A'){
        int client=accept(t->fd-1,NULL,NULL);
        if(client<0){
            if(errno==EAGAIN||errno==EINTR||errno==EWOULDBLOCK)return 0;
            idiom_issue_raise("ProcessFailure","accept failed");
        }
        int flags=fcntl(client,F_GETFL,0);
        if(flags<0||fcntl(client,F_SETFL,flags|O_NONBLOCK)||fcntl(client,F_SETFD,FD_CLOEXEC)){
            close(client);idiom_issue_raise("ProcessFailure","cannot configure stream");
        }
        close(t->fd-1);t->fd=client+1;
        return 2;
    }else if(mode=='W'){
        ssize_t n=send(t->fd-1,t->bytes,t->remaining,MSG_NOSIGNAL|MSG_DONTWAIT);
        if(n<0&&(errno==EAGAIN||errno==EWOULDBLOCK||errno==EINTR))return 0;
        if(n<=0)idiom_issue_raise("ProcessFailure","TCP write failed");
        t->bytes+=n;t->remaining-=(size_t)n;
        if(t->remaining)return 0;
    }else if(mode=='R'){
        unsigned char buffer[8192];
        ssize_t n=recv(t->fd-1,buffer,sizeof buffer,MSG_DONTWAIT);
        if(n<0&&(errno==EAGAIN||errno==EWOULDBLOCK||errno==EINTR))return 0;
        if(n<0)idiom_issue_raise("ProcessFailure","TCP read failed");
        if(n){
            if(fwrite(buffer,1,(size_t)n,stdout)!=(size_t)n||fflush(stdout))
                idiom_issue_raise("ProcessFailure","cannot forward TCP data");
            return 0;
        }
    }
    end86(slot);return 1;
}
static void release78(void){
    clear90();
    for(int i=0;i<32;i++)end86(i);
    for(int i=0;i<32;i++)discard80(i);
    for(int i=0;i<32;i++)idiom_dns_cancel(&requests78[i]);
}
static void resolve78(int slot,const char *host,const char *service){
    if(idiom_dns_begin(&requests78[slot],host,service))
        idiom_issue_raise("ProcessFailure","cannot start resolution");
}
static void await81(int slot,bool addresses,char *first,int timeout){
    struct addrinfo *list=NULL;
    int answer=0,rc;
    long long deadline=timeout?clock84()+timeout:0;
    if(!requests78[slot]||ready84(requests78[slot]->event[0],deadline)<=0){
        idiom_dns_cancel(&requests78[slot]);
        idiom_issue_raise("ProcessFailure","resolution timeout");
    }
    rc=idiom_dns_poll(&requests78[slot],&list,&answer);
    if(first&&!rc&&!answer){
        if(!list||getnameinfo(list->ai_addr,list->ai_addrlen,first,128,NULL,0,NI_NUMERICHOST))rc=-1;
    }
    if(addresses&&!rc&&!answer){
        for(struct addrinfo *a=list;a;a=a->ai_next){
            char host[128];
            if(getnameinfo(a->ai_addr,a->ai_addrlen,host,sizeof host,NULL,0,NI_NUMERICHOST)||
               puts(host)==EOF||fflush(stdout)){rc=-1;break;}
        }
    }
    if(list)freeaddrinfo(list);
    if(rc||answer)idiom_issue_raise("ProcessFailure","resolution failed");
}
/* Each active slot owns one operation. A poll cycle drains at most one
 * chunk per child. No temporary descriptor crosses an issue jump. */
static inline int ready100(const char *kinds,int timeout){
    long long deadline=clock84()+timeout;
    size_t n=strlen(kinds);
    if(n>32)idiom_issue_raise("ProcessFailure","invalid request group");
    char pending[33];memcpy(pending,kinds,n+1);

    for(;;){
        struct pollfd io[65];int opened[32]={0};
        bool fallback=false;
        long long left=deadline-clock84();
        if(left<=0)idiom_issue_raise("ProcessFailure","request group timeout");
        for(size_t i=0;i<n;i++){
            io[i]=(struct pollfd){-1,POLLIN,0};
            if(pending[i]=='-')continue;
            if(pending[i]=='B')io[i].fd=transfers89[i].ready94[0];
            else if(pending[i]=='D')io[i].fd=requests78[i]->event[0];
            else if(tcp86[i].fd){
                io[i].fd=tcp86[i].fd-1;
                if(pending[i]=='W')io[i].events=POLLOUT;
            }else if(strchr("CRWAX",pending[i])){
                struct idiom_dial *d=&probes85[i];
                if(d->dns)io[i].fd=d->dns->event[0];
                else if(d->fd>=0){io[i].fd=d->fd;io[i].events=POLLOUT;}
                else fallback=true;
            }else if(output80[i])io[i].fd=output80[i]-1;
            else{
#ifdef SYS_pidfd_open
                io[i].fd=(int)syscall(SYS_pidfd_open,idiom_process_lookup(children78[i])->pid,0);
#endif
                if(io[i].fd>=0)opened[i]=1;
                else fallback=true;
            }
        }
        size_t width=n;
#ifdef IDIOM_INBOX101
        for(size_t k=0;k<opened101;k++)
            io[width++]=(struct pollfd){inbox101[k].ready,POLLIN,0};
#endif
        int ready=wait96(io,width,-1,fallback?0:(int)left);
        for(size_t i=0;i<n;i++)if(opened[i])close(io[i].fd);
        if(ready<0)idiom_issue_raise("ProcessFailure","request poll failed");
        for(size_t i=0;i<n;i++){
            if(pending[i]=='-')continue;
            if(io[i].revents&POLLNVAL)idiom_issue_raise("ProcessFailure","invalid request");
            if(io[i].revents)return (int)i;
        }
        for(size_t j=n;j<width;j++){
            if(io[j].revents&POLLNVAL)idiom_issue_raise("ProcessFailure","invalid channel");
            if(io[j].revents)return (int)j;
        }
        if(fallback)idiom_issue_raise("ProcessFailure","request descriptor unavailable");
    }
}
static void wait85(const char *kinds,int timeout){
    long long deadline=clock84()+timeout;
    size_t n=strlen(kinds);
    if(n>32)idiom_issue_raise("ProcessFailure","invalid request group");
    char pending[33];memcpy(pending,kinds,n+1);
    for(size_t i=0;i<n;i++)if(pending[i]=='P')close_input82((int)i);
    for(;;){
        struct pollfd io[33];int opened[32]={0};
        int count=0;bool fallback=false;
        long long left=deadline-clock84();
        if(left<=0)idiom_issue_raise("ProcessFailure","request group timeout");
        for(size_t i=0;i<n;i++){
            io[i]=(struct pollfd){-1,POLLIN,0};
            if(pending[i]=='-')continue;
            count++;
            if(pending[i]=='B')io[i].fd=transfers89[i].ready94[0];
            else if(pending[i]=='D')io[i].fd=requests78[i]->event[0];
            else if(tcp86[i].fd){
                io[i].fd=tcp86[i].fd-1;
                if(pending[i]=='W')io[i].events=POLLOUT;
            }else if(strchr("CRWAX",pending[i])){
                struct idiom_dial *d=&probes85[i];
                if(d->dns)io[i].fd=d->dns->event[0];
                else if(d->fd>=0){io[i].fd=d->fd;io[i].events=POLLOUT;}
                else fallback=true;
            }else if(output80[i])io[i].fd=output80[i]-1;
            else{
#ifdef SYS_pidfd_open
                io[i].fd=(int)syscall(SYS_pidfd_open,idiom_process_lookup(children78[i])->pid,0);
#endif
                if(io[i].fd>=0)opened[i]=1;
                else fallback=true;
            }
        }
        if(!count)return;
        int ready=wait96(io,n,-1,fallback?1:(int)left),saved=errno;
        for(size_t i=0;i<n;i++)if(opened[i])close(io[i].fd);
        if(ready<0){
            if(saved==EINTR)continue;
            idiom_issue_raise("ProcessFailure","request poll failed");
        }
        for(size_t i=0;i<n;i++){
            if(pending[i]=='-'||(io[i].fd>=0&&!io[i].revents))continue;
            if(pending[i]=='B'){
                /* A barrier observes readiness. Only take or cancel consumes it. */
                if(!(io[i].revents&POLLIN))idiom_issue_raise("ProcessFailure","exchange notification failed");
            }else if(strchr("CRWAX",pending[i])){
                int state=progress86((int)i,pending[i]);
                if(state==2)pending[i]='R';
                if(state!=1)continue;
            }else if(pending[i]=='D'){
                await81((int)i,false,NULL,0);
            }else if(output80[i]){
                unsigned char bytes[8192];
                ssize_t got=read(output80[i]-1,bytes,sizeof bytes);
                if(got<0&&errno==EINTR)continue;
                if(got<0||fwrite(bytes,1,(size_t)got,stdout)!=(size_t)got||fflush(stdout))
                    idiom_issue_raise("ProcessFailure","cannot forward child output");
                if(!got)discard80((int)i);
                continue;
            }else{
                if(io[i].fd<0){
                    siginfo_t info={0};
                    pid_t pid=idiom_process_lookup(children78[i])->pid;
                    if(waitid(P_PID,(id_t)pid,&info,WEXITED|WNOHANG|WNOWAIT)){
                        if(errno==EINTR)continue;
                        idiom_issue_raise("ProcessFailure","process wait failed");
                    }
                    if(info.si_pid!=pid)continue;
                }
                finish80((int)i,false,0);
            }
            pending[i]='-';
            if(!--count)return;
        }
    }
}
/* One newline-delimited reply per exchange. Do not consume the next frame. */
static void exchange87(int slot,const char *arg,int timeout){
    long long deadline=clock84()+timeout;
    if(!tcp86[slot].fd){
        char only[33];memset(only,'-',slot);only[slot]='X';only[slot+1]=0;
        wait85(only,timeout);
    }
    if(strchr(arg,'\n')||strchr(arg,'\r'))idiom_issue_raise("ProcessFailure","invalid stream line");
    int fd=tcp86[slot].fd-1;
    size_t length=strlen(arg),sent=0;
    for(;;){
        long long left=deadline-clock84();
        if(left<=0)idiom_issue_raise("ProcessFailure","exchange timeout");
        struct pollfd p={fd,sent<=length?POLLOUT:POLLIN,0};
        int ready=wait_one97(&p,(int)left);
        if(!ready)idiom_issue_raise("ProcessFailure","exchange timeout");
        if(ready<0&&errno==EINTR)continue;
        if(ready<0)idiom_issue_raise("ProcessFailure","exchange poll failed");
        unsigned char byte=0;
        bool writing=sent<=length;
        ssize_t n=writing?send(fd,sent==length?"\n":arg+sent,sent==length?1:length-sent,MSG_NOSIGNAL|MSG_DONTWAIT)
                         :recv(fd,&byte,1,MSG_DONTWAIT);
        if(n<0&&(errno==EAGAIN||errno==EWOULDBLOCK||errno==EINTR))continue;
        if(n<=0)idiom_issue_raise("ProcessFailure","stream closed");
        if(writing){sent+=(size_t)n;continue;}
        if(putchar(byte)==EOF)idiom_issue_raise("ProcessFailure","stream output failed");
        if(byte=='\n'){
            if(fflush(stdout))idiom_issue_raise("ProcessFailure","stream output failed");
            return;
        }
    }
}
/* A single deadline bounds connection, send and receive. The hex input
 * is decoded in bounded chunks, with no buffer surviving an issue jump. */
static void start91(int slot,const char *hex,size_t need,int timeout,int source){
    struct transfer89 *t=transfers89+slot;
    size_t len=hex?strlen(hex):0;
    if(t->active||need>8388608||(len&1)||(hex&&strspn(hex,"0123456789abcdefABCDEF")!=len))
        idiom_issue_raise("ProcessFailure","invalid binary exchange");
    long long deadline=clock84()+timeout;
    if(!tcp86[slot].fd){
        char only[33];memset(only,'-',slot);only[slot]='X';only[slot+1]=0;
        wait85(only,timeout);
    }
    *t=(struct transfer89){.fd=tcp86[slot].fd-1,.deadline=deadline,.hex=hex,.size=need,.reply=malloc(need?need:1)};
    if(source>=0){
        t->length=results90[source].size;
        t->raw=malloc(t->length+1);
        if(t->raw)memcpy(t->raw,results90[source].bytes,t->length);
    }
    bool opened=pipe(t->ready94)==0;
    if(!opened||fcntl(t->ready94[0],F_SETFD,FD_CLOEXEC)<0||fcntl(t->ready94[1],F_SETFD,FD_CLOEXEC)<0||
       (source>=0&&!t->raw)||!t->reply||pthread_create(&t->thread,NULL,run89,t)){
        if(opened){close(t->ready94[0]);close(t->ready94[1]);}
        free(t->raw);free(t->reply);*t=(struct transfer89){0};
        idiom_issue_raise("ProcessFailure","cannot start exchange");
    }
    t->active=true;
}
static void begin89(int slot,const char *hex,size_t need,int timeout){start91(slot,hex,need,timeout,-1);}
static void duplex88(int slot,const char *hex,size_t need,int timeout){
    long long deadline=clock84()+timeout;
    size_t len=strlen(hex);
    if((len&1)||strspn(hex,"0123456789abcdefABCDEF")!=len)
        idiom_issue_raise("ProcessFailure","invalid hex bytes");
    if(!tcp86[slot].fd){
        char only[33];memset(only,'-',slot);only[slot]='X';only[slot+1]=0;
        wait85(only,timeout);
    }
    int fd=tcp86[slot].fd-1;
    while(len||need){
        long long left=deadline-clock84();
        if(left<=0)idiom_issue_raise("ProcessFailure","exchange timeout");
        struct pollfd p={fd,(need?POLLIN:0)|(len?POLLOUT:0),0};
        int rc=wait_one97(&p,(int)left);
        if(rc<0&&errno==EINTR)continue;
        if(rc<=0)idiom_issue_raise("ProcessFailure",rc?"exchange poll failed":"exchange timeout");
        unsigned char bytes[4096];
        if(need&&(p.revents&(POLLIN|POLLHUP|POLLERR|POLLNVAL))){
            ssize_t n=recv(fd,bytes,need<sizeof bytes?need:sizeof bytes,MSG_DONTWAIT);
            if(n>0){
                if(fwrite(bytes,1,n,stdout)!=(size_t)n||fflush(stdout))
                    idiom_issue_raise("ProcessFailure","stream output failed");
                need-=(size_t)n;
            }else if(!n||(errno!=EINTR&&errno!=EAGAIN&&errno!=EWOULDBLOCK))
                idiom_issue_raise("ProcessFailure","stream closed");
        }
        if(len&&(p.revents&(POLLOUT|POLLHUP|POLLERR|POLLNVAL))){
            size_t count=len/2<sizeof bytes?len/2:sizeof bytes;
            for(size_t i=0;i<count;i++){
                char pair[]={hex[i*2],hex[i*2+1],0};
                bytes[i]=(unsigned char)strtoul(pair,NULL,16);
            }
            ssize_t n=send(fd,bytes,count,MSG_DONTWAIT|MSG_NOSIGNAL);
            if(n>0){hex+=2*n;len-=2*n;}
            else if(!n||(errno!=EINTR&&errno!=EAGAIN&&errno!=EWOULDBLOCK))
                idiom_issue_raise("ProcessFailure","stream closed");
        }
    }
}
static void launch78(int slot,const char *path){
    const char *args[]={path};
    children78[slot]=idiom_process_start_scoped((idiom_list_str){args,1,1});
}
#endif
