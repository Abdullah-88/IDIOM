/* Run the single-file native checker in a fresh process per source. */
#include <sys/wait.h>
static int project74_walk(const char *root,bool fmt,size_t *count,int depth){
    if(depth>64){fprintf(stderr,"Project nesting limit at %s\n",root);return 1;}
    struct dirent **entries=NULL;
    int n=scandir(root,&entries,NULL,alphasort),rc=0;
    if(n<0){perror(root);return 1;}
    for(int i=0;i<n;i++){
        char path[PATH_MAX];
        const char *name=entries[i]->d_name;
        if(!strcmp(name,".")||!strcmp(name,".."))continue;
        int len=snprintf(path,sizeof(path),"%s/%s",root,name);
        if(len<0||(size_t)len>=sizeof(path)){rc=1;continue;}
        struct stat st;
        if(lstat(path,&st)){perror(path);rc=1;continue;}
        if(S_ISLNK(st.st_mode)){fprintf(stderr,"Refusing linked path %s\n",path);rc=1;continue;}
        if(S_ISDIR(st.st_mode)){rc|=project74_walk(path,fmt,count,depth+1);continue;}
        if(len<6||strcmp(path+len-6,".idiom"))continue;
        if(!S_ISREG(st.st_mode)){rc=1;continue;}
        (*count)++;
        pid_t pid=fork();
        if(pid<0){perror("fork");rc=1;continue;}
        if(!pid){
            if(fmt)execl("/proc/self/exe","idiom","fmt","--check",path,(char*)NULL);
            else execl("/proc/self/exe","idiom","lint",path,(char*)NULL);
            perror("idiom");_exit(127);
        }
        int status;pid_t result;
        do{result=waitpid(pid,&status,0);}while(result<0&&errno==EINTR);
        if(result!=pid||!WIFEXITED(status)||WEXITSTATUS(status)){
            fprintf(stderr,"Check failed for %s\n",path);rc=1;
        }
    }
    for(int i=0;i<n;i++)free(entries[i]);
    free(entries);return rc;
}
static int project74_check(bool fmt){
    struct stat st;
    if(lstat("idiom.toml",&st)||!S_ISREG(st.st_mode)){
        fprintf(stderr,"Run from the project root.\n");return 2;
    }
    const char *roots[]={"src","tests","test"};
    int rc=0;size_t count=0;
    for(int i=0;i<3;i++){
        if(lstat(roots[i],&st)){if(errno!=ENOENT){perror(roots[i]);rc=1;}continue;}
        if(!S_ISDIR(st.st_mode)){fprintf(stderr,"Invalid directory %s\n",roots[i]);rc=1;continue;}
        rc|=project74_walk(roots[i],fmt,&count,0);
    }
    if(!count){fprintf(stderr,"No IDIOM source files found.\n");return 2;}
    return rc;
}
