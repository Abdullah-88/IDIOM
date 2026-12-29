#ifndef IDIOM_TOPOLOGY100_H
#define IDIOM_TOPOLOGY100_H
/* Incoming edges use zero-based argument indices. A colon terminates the
   list. Build the reverse adjacency list and validate before any dispatch. */
struct vertex100 {size_t degree,seen,first;char *value;};
struct edge100 {size_t to,next;};
static int run100(int,char **);
static size_t *widths100;
int main(int argc,char **argv){
    if(argc<2)return 0;
    size_t n=(size_t)argc-1,capacity=0,used=0,head=0,tail=0;
    int status=1;size_t bad100=0;
    struct vertex100 *v=calloc(n,sizeof *v);
    struct edge100 *edge=NULL;
    size_t *queue=calloc(n,sizeof *queue);
    char **sorted=calloc(n+2,sizeof *sorted);
    widths100=calloc(n+1,sizeof *widths100);
    if(!v||!queue||!sorted||!widths100)goto done;
    sorted[0]=argv[0];
    for(size_t i=0;i<n;i++){
        bad100=i;
        char *s=argv[i+1];
        while(*s!=':'){
            if(*s<'0'||*s>'9')goto invalid;
            size_t from=0;
            do{
                unsigned digit=(unsigned)(*s++-'0');
                if(from>(SIZE_MAX-digit)/10)goto invalid;
                from=10*from+digit;
            }while(*s>='0'&&*s<='9');
            if(from>=n||from==i||v[from].seen==i+1)goto invalid;
            v[from].seen=i+1;
            if(used==capacity){
                if(capacity>SIZE_MAX/sizeof *edge/2)goto done;
                capacity=capacity?capacity*2:16;
                struct edge100 *grown=realloc(edge,capacity*sizeof *edge);
                if(!grown)goto done;
                edge=grown;
            }
            edge[used]=(struct edge100){i,v[from].first};
            v[from].first=++used;
            v[i].degree++;
            if(*s==':')break;
            if(*s++!=','||*s==':')goto invalid;
        }
        v[i].value=s+1;
        if(!v[i].degree)queue[tail++]=i;
    }
    while(head<tail){
        size_t stop=tail-head>64/FAN99?head+64/FAN99:tail;
        widths100[head+1]=stop-head;
        while(head<stop){
            size_t node=queue[head++];
            sorted[head]=v[node].value;
            for(size_t j=v[node].first;j;j=edge[j-1].next){
                size_t child=edge[j-1].to;
                if(!--v[child].degree)queue[tail++]=child;
            }
        }
    }
    if(tail!=n){fputs("graph dependency cycle\n",stderr);goto done;}
    status=run100(argc,sorted);
    goto done;
invalid:
    fprintf(stderr,"invalid graph dependency at argument %zu\n",bad100);
done:
    free(widths100);free(sorted);free(queue);free(edge);free(v);
    return status;
}
#define main run100
#endif
