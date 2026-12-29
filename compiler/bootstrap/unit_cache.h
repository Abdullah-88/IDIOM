/* R9 interface-projection C99 cache, not an executable/object cache.
 * Same trust model as E3B: cooperative local writers, private project files.
 * Always rerun graph admission, ABI/effect validation, C compiler and linker. */
static bool r9_unit_cached=false;
#define R9_CACHE_DIR ".idiom-separate-cache"
#define R9_CACHE_MAGIC "IDIOM-R9-UNIT-C99-1\n"
static bool r9_cache_directory(void){
    bool created=mkdir(R9_CACHE_DIR,0700)==0;if(!created&&errno!=EEXIST)return false;
    struct stat st;if(lstat(R9_CACHE_DIR,&st)||!S_ISDIR(st.st_mode)||st.st_uid!=geteuid()||(st.st_mode&077))return false;
    if(created&&!e3_create_file(R9_CACHE_DIR "/.owner",R9_CACHE_MAGIC)){rmdir(R9_CACHE_DIR);return false;}
    size_t n;char *mark=e3b_read_file(R9_CACHE_DIR "/.owner",128,&n,false,false);bool ok=mark&&n==strlen(R9_CACHE_MAGIC)&&!memcmp(mark,R9_CACHE_MAGIC,n);free(mark);return ok;
}
static bool r9_unit_key(const char *unit,size_t n,char key[65]){
    size_t en;char *exe=e3b_read_file("/proc/self/exe",32*1024*1024,&en,true,false);if(!exe)return false;
    E3BSha s=e3b_sha_init();e3b_sha_add(&s,R9_CACHE_MAGIC,strlen(R9_CACHE_MAGIC));e3b_sha_add(&s,exe,en);free(exe);e3b_sha_add(&s,unit,n);e3b_sha_finish(&s,key);return true;
}
static char *r9_unit_get(const char *key){
    char path[PATH_MAX];if(!e3_path(path,R9_CACHE_DIR,key,".c99"))return NULL;
    size_t n;char *raw=e3b_read_file(path,S1_OUTPUT_MAX+256,&n,false,true);if(!raw)return NULL;
    size_t magic=strlen(R9_CACHE_MAGIC),head=magic+130;char digest[65];
    bool ok=n>head&&!memcmp(raw,R9_CACHE_MAGIC,magic)&&!memcmp(raw+magic,key,64)&&raw[magic+64]=='\n'&&raw[head-1]=='\n';
    if(ok){e3b_digest(raw+head,n-head,digest);ok=!memcmp(raw+magic+65,digest,64)&&e3b_payload_valid(raw+head,n-head);}
    if(!ok){free(raw);return NULL;}memmove(raw,raw+head,n-head+1);return raw;
}
static void r9_unit_put(const char *key,const char *raw){
    size_t n=strlen(raw);if(!e3b_payload_valid(raw,n))return;
    char dest[PATH_MAX],tmp[]=R9_CACHE_DIR "/.unit-XXXXXX",digest[65];if(!e3_path(dest,R9_CACHE_DIR,key,".c99"))return;
    int fd=mkstemp(tmp);if(fd<0)return;FILE *f=fdopen(fd,"wb");if(!f){close(fd);unlink(tmp);return;}
    e3b_digest(raw,n,digest);bool ok=fprintf(f,"%s%s\n%s\n",R9_CACHE_MAGIC,key,digest)>0&&fwrite(raw,1,n,f)==n;if(fclose(f))ok=false;
    /* Atomic no-overwrite publication. An existing invalid entry is never used
     * or overwritten; delete it explicitly to re-enable hits. */
    if(ok)(void)link(tmp,dest);
    unlink(tmp);
}

static bool r9_cache_entry(const char *name){
    if(strlen(name)!=68||(strcmp(name+64,".c99")&&strcmp(name+64,".elf")))return false;
    for(int i=0;i<64;i++)if(!strchr("0123456789abcdef",name[i]))return false;
    char path[PATH_MAX];struct stat st;return e3_path(path,R9_CACHE_DIR,name,"")&&!lstat(path,&st)&&S_ISREG(st.st_mode)&&st.st_uid==geteuid()&&st.st_nlink==1&&!(st.st_mode&077);
}
static int r9_cache_clean(void){
    struct stat st;if(lstat(R9_CACHE_DIR,&st))return errno==ENOENT?0:cli_error("cannot inspect separate cache");
    if(!r9_cache_directory())return cli_error("not a recognized separate cache");
    DIR *d=opendir(R9_CACHE_DIR);if(!d)return cli_error("cannot open separate cache");struct dirent *ent;bool ok=true;
    while((ent=readdir(d)))if(strcmp(ent->d_name,".")&&strcmp(ent->d_name,"..")&&strcmp(ent->d_name,".owner")&&!r9_cache_entry(ent->d_name))ok=false;
    if(ok){rewinddir(d);while((ent=readdir(d)))if(strcmp(ent->d_name,".")&&strcmp(ent->d_name,"..")&&strcmp(ent->d_name,".owner")){
        char path[PATH_MAX];if(!r9_cache_entry(ent->d_name)||!e3_path(path,R9_CACHE_DIR,ent->d_name,"")||unlink(path)){ok=false;break;}}}
    closedir(d);if(!ok)return cli_error("unrecognized or busy separate cache; not removed");
    if(unlink(R9_CACHE_DIR "/.owner")||rmdir(R9_CACHE_DIR))return cli_error("cannot remove separate cache");
    return 0;
}
