/* E3B: content-addressed whole-program C emission cache and source lock.
 * The compiler core remains the sole language compiler. No executable cache.
 * Trusted local project, cooperative filesystem writers; not an adversarial cache. */
#include <stdint.h>
#define E3B_CACHE ".idiom-cache"
#define E3B_LOCK "idiom.lock"
#define E3B_MAGIC "IDIOM-E3B-CACHE1\n"
#define E3B_LOCK_MAGIC "IDIOM-E3B-LOCK1\n"
#define E3B_LOCK_MAX 32768
static bool e3b_cached=false,e3b_locked=false;
static char e3b_entry[E3_WORD+16]="src/main.idiom";
typedef struct {uint32_t h[8];uint64_t len;unsigned char block[64];size_t used;} E3BSha;
static uint32_t e3b_rotr(uint32_t x,unsigned n){return (x>>n)|(x<<(32-n));}
static void e3b_sha_block(E3BSha *s){
    static const uint32_t k[64]={0x428a2f98,0x71374491,0xb5c0fbcf,0xe9b5dba5,0x3956c25b,0x59f111f1,0x923f82a4,0xab1c5ed5,0xd807aa98,0x12835b01,0x243185be,0x550c7dc3,0x72be5d74,0x80deb1fe,0x9bdc06a7,0xc19bf174,0xe49b69c1,0xefbe4786,0x0fc19dc6,0x240ca1cc,0x2de92c6f,0x4a7484aa,0x5cb0a9dc,0x76f988da,0x983e5152,0xa831c66d,0xb00327c8,0xbf597fc7,0xc6e00bf3,0xd5a79147,0x06ca6351,0x14292967,0x27b70a85,0x2e1b2138,0x4d2c6dfc,0x53380d13,0x650a7354,0x766a0abb,0x81c2c92e,0x92722c85,0xa2bfe8a1,0xa81a664b,0xc24b8b70,0xc76c51a3,0xd192e819,0xd6990624,0xf40e3585,0x106aa070,0x19a4c116,0x1e376c08,0x2748774c,0x34b0bcb5,0x391c0cb3,0x4ed8aa4a,0x5b9cca4f,0x682e6ff3,0x748f82ee,0x78a5636f,0x84c87814,0x8cc70208,0x90befffa,0xa4506ceb,0xbef9a3f7,0xc67178f2};
    uint32_t w[64];for(unsigned i=0;i<16;i++){unsigned j=i*4;w[i]=((uint32_t)s->block[j]<<24)|((uint32_t)s->block[j+1]<<16)|((uint32_t)s->block[j+2]<<8)|s->block[j+3];}
    for(unsigned i=16;i<64;i++){uint32_t a=w[i-15],b=w[i-2];w[i]=w[i-16]+(e3b_rotr(a,7)^e3b_rotr(a,18)^(a>>3))+w[i-7]+(e3b_rotr(b,17)^e3b_rotr(b,19)^(b>>10));}
    uint32_t a=s->h[0],b=s->h[1],c=s->h[2],d=s->h[3],e=s->h[4],f=s->h[5],g=s->h[6],h=s->h[7];
    for(unsigned i=0;i<64;i++){uint32_t t=h+(e3b_rotr(e,6)^e3b_rotr(e,11)^e3b_rotr(e,25))+((e&f)^((~e)&g))+k[i]+w[i];uint32_t u=(e3b_rotr(a,2)^e3b_rotr(a,13)^e3b_rotr(a,22))+((a&b)^(a&c)^(b&c));h=g;g=f;f=e;e=d+t;d=c;c=b;b=a;a=t+u;}
    s->h[0]+=a;s->h[1]+=b;s->h[2]+=c;s->h[3]+=d;s->h[4]+=e;s->h[5]+=f;s->h[6]+=g;s->h[7]+=h;
}
static E3BSha e3b_sha_init(void){E3BSha s={{0x6a09e667,0xbb67ae85,0x3c6ef372,0xa54ff53a,0x510e527f,0x9b05688c,0x1f83d9ab,0x5be0cd19},0,{0},0};return s;}
static void e3b_sha_add(E3BSha *s,const void *data,size_t n){const unsigned char *p=data;s->len+=(uint64_t)n;while(n){size_t k=64-s->used;if(k>n)k=n;memcpy(s->block+s->used,p,k);s->used+=k;p+=k;n-=k;if(s->used==64){e3b_sha_block(s);s->used=0;}}}
static void e3b_sha_finish(E3BSha *s,char out[65]){uint64_t bits=s->len*8;unsigned char tail[128]={0x80};size_t n=s->used<56?56-s->used:120-s->used;for(unsigned i=0;i<8;i++)tail[n+i]=(unsigned char)(bits>>(56-i*8));e3b_sha_add(s,tail,n+8);static const char hex[]="0123456789abcdef";for(unsigned i=0;i<64;i++)out[i]=hex[(s->h[i/8]>>(28-(i%8)*4))&15];out[64]=0;}
static void e3b_digest(const void *data,size_t n,char out[65]){E3BSha s=e3b_sha_init();e3b_sha_add(&s,data,n);e3b_sha_finish(&s,out);}
/* bounded reads, no following symlinks except the kernel's /proc/self/exe */
static char *e3b_read_file(const char *path,size_t max,size_t *n,bool exe,bool private_file){
    int fd=open(path,O_RDONLY|O_NONBLOCK|O_CLOEXEC|(exe?0:O_NOFOLLOW));if(fd<0)return NULL;struct stat st;
    if(fstat(fd,&st)||!S_ISREG(st.st_mode)||st.st_size<0||(uintmax_t)st.st_size>max||(private_file&&(st.st_uid!=geteuid()||st.st_nlink!=1||(st.st_mode&077)))){close(fd);return NULL;}
    FILE *f=fdopen(fd,"rb");if(!f){close(fd);return NULL;}char *p=malloc(max+1);if(!p){fclose(f);return NULL;}*n=fread(p,1,max+1,f);bool ok=!ferror(f)&&*n<=max;fclose(f);if(!ok){free(p);return NULL;}/* max+1 allocated; n <= max */p[*n]=0;return p;
}
static bool e3b_append(char *buf,size_t *used,const char *name,const char *hash){int n=snprintf(buf+*used,E3B_LOCK_MAX-*used,"%s %s\n",name,hash);if(n<0||(size_t)n>=E3B_LOCK_MAX-*used)return false;*used+=(size_t)n;return true;}
/* This lock is a local reproducibility receipt, not a registry/package resolver.
 * Stable across project relocation; raw source bytes and resolution order bound. */
static char *e3b_lock_text(E3Graph *g,const char *raw,size_t n){
    size_t m=0;char *manifest=e3b_read_file("idiom.toml",4096,&m,false,false);if(!manifest)return NULL;
    char *buf=malloc(E3B_LOCK_MAX);if(!buf){free(manifest);return NULL;}strcpy(buf,E3B_LOCK_MAGIC);size_t used=strlen(buf);char h[65];e3b_digest(manifest,m,h);free(manifest);
    if(!e3b_append(buf,&used,"manifest",h))goto fail;
    if(!g){e3b_digest(raw,n,h);if(!e3b_append(buf,&used,e3b_entry,h))goto fail;}
    else for(int i=0;i<g->no;i++){int j=g->order[i];E3Module *mod=&g->m[j];char name[E3_WORD+32];
        if(!j)strcpy(name,e3b_entry);else snprintf(name,sizeof name,"%s/%s.idiom",e3_inside(mod->path,g->base)?"src":(*g->deps&&e3_inside(mod->path,g->deps)?"deps":"stdlib"),mod->name);
        e3b_digest(mod->raw,strlen(mod->raw),h);if(!e3b_append(buf,&used,name,h))goto fail;
    }
    return buf;
fail:free(buf);return NULL;
}
static bool e3b_lock_matches(const char *expected){size_t n=0;char *p=e3b_read_file(E3B_LOCK,E3B_LOCK_MAX,&n,false,false);bool ok=p&&n==strlen(expected)&&!memcmp(p,expected,n);free(p);return ok;}
static bool e3b_key(const char *lock,const char *input,char out[65]){size_t n;char *exe=e3b_read_file("/proc/self/exe",32*1024*1024,&n,true,false);if(!exe)return false;char compiler[65];e3b_digest(exe,n,compiler);free(exe);E3BSha s=e3b_sha_init();e3b_sha_add(&s,E3B_MAGIC,strlen(E3B_MAGIC));e3b_sha_add(&s,compiler,64);e3b_sha_add(&s,lock,strlen(lock)+1);e3b_sha_add(&s,input,strlen(input));e3b_sha_finish(&s,out);return true;}
static bool e3b_payload_valid(const char *p,size_t n){return n&&n<=S1_OUTPUT_MAX&&p[n-1]=='\n'&&(n==1||p[n-2]!='\n')&&!memchr(p,0,n)&&!memchr(p,'\r',n)&&idiom_valid_utf8((const unsigned char *)p,n);}
static char *e3b_cache_read(const char *key,size_t *n){size_t total;char *p=e3b_read_file(E3B_CACHE,S1_OUTPUT_MAX+256,&total,false,true);if(!p)return NULL;size_t offset=strlen(E3B_MAGIC),head=offset+130;char h[65];bool ok=total>head&&!memcmp(p,E3B_MAGIC,offset)&&!memcmp(p+offset,key,64)&&p[offset+64]=='\n'&&p[offset+129]=='\n';if(ok){*n=total-head;e3b_digest(p+head,*n,h);ok=!memcmp(p+offset+65,h,64)&&e3b_payload_valid(p+head,*n);}if(!ok){free(p);return NULL;}memmove(p,p+head,*n);p[*n]=0;return p;}
/* Existing unrecognized, non-private or linked cache files are never overwritten. */
static bool e3b_cache_owned(void){size_t n;char *p=e3b_read_file(E3B_CACHE,S1_OUTPUT_MAX+256,&n,false,true);bool ok=p&&n>=strlen(E3B_MAGIC)&&!memcmp(p,E3B_MAGIC,strlen(E3B_MAGIC));free(p);return ok;}
static bool e3b_cache_store(const char *key,const char *data,size_t n,const struct stat *src){
    struct stat st;if(!lstat(E3B_CACHE,&st)){if(!e3b_cache_owned())return false;}else if(errno!=ENOENT)return false;
    size_t head=strlen(E3B_MAGIC)+130;char *p=malloc(head+n+1);if(!p)return false;char h[65];e3b_digest(data,n,h);int k=snprintf(p,head+1,"%s%s\n%s\n",E3B_MAGIC,key,h);if(k<0||(size_t)k!=head){free(p);return false;}memcpy(p+head,data,n);Target t=target_open(E3B_CACHE);int rc=platform_atomic(&t,src,p,head+n);if(t.fd>=0)close(t.fd);free(t.dir);free(p);return !rc;
}
