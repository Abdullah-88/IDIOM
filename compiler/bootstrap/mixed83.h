#include "ranges94.h"
/* Binary owner + borrowed parameter pipelines. Encode typed bindings by
 * ordinal so local names, paths and declarations never enter the archive. */
static int lookup83(char names[][64],int n,const char *s){
    for(int i=0;i<n;i++)if(!strcmp(names[i],s))return i;
    return -1;
}
static bool encodeMixed83(FILE *out,const char *name,const char *type,const char *src){
    char types[26][64],names[96][64],var[64],typ[64],arg[64],callee[64];
    unsigned char modes[96];int nt=1,nv=0,n=0;
    strcpy(types[0],type);
    while(!strncmp(src," and ",5)){
        if(nt==26||sscanf(src," and %63s%n",typ,&n)!=1||!id82(typ)||!isupper((unsigned char)*typ)||lookup83(types,nt,typ)>=0)return false;
        strcpy(types[nt++],typ);src+=n;
    }
    if(!token82(out,type))return false;
    fputc(255,out);fputc(nt,out);
    for(int i=1;i<nt;i++)if(!token82(out,types[i]))return false;
    n=0;
    if(sscanf(src," taking %63s of type %63s%n",names[0],typ,&n)!=2||!n||!id82(names[0])||strcmp(type,typ))return false;
    src+=n;nv=1;modes[0]=255;
    while(!strncmp(src," and ",5)){
        n=0;
        if(nv==32||sscanf(src," and %63s of type borrowed %63s%n",var,typ,&n)!=2||!n||
           !id82(var)||lookup83(names,nv,var)>=0)return false;
        int k=lookup83(types,nt,typ);if(k<0)return false;
        strcpy(names[nv],var);modes[nv++]=(unsigned char)k;src+=n;
    }
    if(nv<2)return false;
    fputc(nv,out);fwrite(modes+1,1,nv-1,out);
    n=0;
    if(sscanf(src," giving back %63s implements%n",typ,&n)!=1||!n||strcmp(typ,type))return false;
    src+=n;
    int owner=0;
    while(!strncmp(src,"\n        ",9)){
        src+=9;n=0;
        if(sscanf(src,"give back %63s%n",var,&n)==1&&n){
            if(strcmp(names[owner],var)||strcmp(src+n,"\n"))return false;
            fputc(1,out);return !ferror(out);
        }
        if(!strncmp(src,"if number of arguments ",23)){
            const char *tail=src+23;
            const char *operators[]={"at least ","less than ","is not ","is ","greater than ","at most "};
            int code=0;
            while(code<6&&strncmp(tail,operators[code],strlen(operators[code])))code++;
            if(code==6)return false;
            tail+=strlen(operators[code]);
            bool equal=code==2||code==3,invert=code==1||code==2||code==5;
            char rhs[64];int threshold=0,width=0;
            if(!bound94(&tail,0,0,&threshold))return false;
            if(code>=4&&++threshold>9999)return false;
            if(sscanf(tail," then\n            show read resource byte at %63s\n        otherwise\n            show read resource byte at %63s%n",arg,rhs,&width)!=2||!width)return false;
            char expected[320];
            int len=snprintf(expected,sizeof expected," then\n            show read resource byte at %s\n        otherwise\n            show read resource byte at %s",arg,rhs);
            if(len!=width||strncmp(tail,expected,width))return false;
            int a=lookup83(names,nv,arg),b=lookup83(names,nv,rhs);
            if(a<0||b<0||modes[a]==255||modes[b]==255)return false;
            fputc(equal?11:10,out);fputc(threshold>>8,out);fputc(threshold&255,out);
            fputc(invert?b:a,out);fputc(invert?a:b,out);n=(int)(tail-src)+width;
        }else if(!strncmp(src,"for ",4)){
            int outer=trips94(src,var,&n);
            if(!outer||lookup83(names,nv,var)>=0)return false;
            int inner=1,consumed=0;
            if(!strncmp(src+n,"\n            for ",17)){
                char nested[64];
                inner=trips94(src+n+13,nested,&consumed);
                if(!inner||inner*outer>64||!strcmp(nested,var)||lookup83(names,nv,nested)>=0)return false;
                n+=13+consumed;
            }
            const char *prefix=consumed?"\n                show read resource byte at ":"\n            show read resource byte at ";
            unsigned char refs[16];int count=0,used=0;
            while(!strncmp(src+n,prefix,strlen(prefix))){
                if(count==16||sscanf(src+n+strlen(prefix),"%63s%n",arg,&used)!=1)return false;
                int k=lookup83(names,nv,arg);if(k<0||modes[k]==255)return false;
                refs[count++]=(unsigned char)k;n+=(int)strlen(prefix)+used;
            }
            if(!count)return false;
            for(int rep=0;rep<inner;rep++){
                fputc(9,out);fputc(count,out);fputc(outer,out);
                fwrite(refs,1,count,out);
            }
        }else if(sscanf(src,"show read resource byte at %63s%n",arg,&n)==1&&n){
            int k=lookup83(names,nv,arg);if(k<0||modes[k]==255)return false;
            fputc(4,out);fputc(k,out);
        }else{
            if(nv>=96)return false;
            n=0;
            if(sscanf(src,"create %63s of type borrowed %63s set to %63s%n",var,typ,arg,&n)==3&&n){
                int k=lookup83(names,nv,arg);
                if(k<0||modes[k]==255||strcmp(types[modes[k]],typ))return false;
                fputc(5,out);fputc(k,out);modes[nv]=modes[k];
            }else{
                n=0;
                if(sscanf(src,"create %63s of type %63s set to %63s taking %63s%n",var,typ,callee,arg,&n)!=4||
                   !n||strcmp(type,typ)||strcmp(arg,names[owner])||!strcmp(name,callee))return false;
                unsigned char args[31];int count=0;
                while(!strncmp(src+n," and ",5)){
                    int used=0;
                    if(count==31||sscanf(src+n," and %63s%n",arg,&used)!=1||!used)return false;
                    int j=lookup83(names,nv,arg);
                    if(j<0||modes[j]==255)return false;
                    args[count++]=(unsigned char)j;n+=used;
                }
                fputc(count?6:2,out);if(!token82(out,callee))return false;
                if(count){fputc(count,out);fwrite(args,1,count,out);}
                modes[nv]=255;owner=nv;
            }
            if(!id82(var)||lookup83(names,nv,var)>=0)return false;
            strcpy(names[nv++],var);
        }
        src+=n;
    }
    return false;
}
static bool readToken82(const unsigned char **p,const unsigned char *end,char *name);
static bool decodeMixed83(FILE *f,const char *type,const unsigned char **cursor,const unsigned char *end){
    const unsigned char *p=*cursor;
    char types[26][64],callee[64];unsigned char modes[96];
    if(p==end)return false;
    int nt=*p++;if(nt<1||nt>26)return false;
    strcpy(types[0],type);
    for(int j=1;j<nt;j++){
        if(!readToken82(&p,end,types[j])||lookup83(types,j,types[j])>=0)return false;
        fprintf(f," and %s",types[j]);
    }
    if(p==end)return false;
    int nv=*p++,owner=0;
    if(nv<2||nv>32||end-p<nv-1)return false;
    fprintf(f," taking value0 of type %s",type);modes[0]=255;
    for(int j=1;j<nv;j++){
        modes[j]=*p++;if(modes[j]>=nt)return false;
        fprintf(f," and value%d of type borrowed %s",j,types[modes[j]]);
    }
    fprintf(f," giving back %s implements\n",type);
    while(p<end&&*p!=1){
        int op=*p++;
        if(op==10||op==11){
            if(end-p<4)return false;
            int limit=256*p[0]+p[1],a=p[2],b=p[3];p+=4;
            if(limit>9999||a>=nv||b>=nv||modes[a]==255||modes[b]==255)return false;
            fprintf(f,"        if number of arguments %s %d then\n            show read resource byte at value%d\n        otherwise\n            show read resource byte at value%d\n",op==11?"is":"at least",limit,a,b);
        }else if(op==9){
            if(end-p<2)return false;
            int count=*p++,reps=*p++;
            if(!count||count>16||!reps||reps>32||end-p<count)return false;
            for(int j=0;j<count;j++)if(p[j]>=nv||modes[p[j]]==255)return false;
            while(reps--)for(int j=0;j<count;j++)
                fprintf(f,"        show read resource byte at value%d\n",p[j]);
            p+=count;
        }else if(op==2||op==6){
            if(nv==96||!readToken82(&p,end,callee))return false;
            fprintf(f,"        create value%d of type %s set to %s taking value%d",nv,type,callee,owner);
            if(op==6){
                if(p==end)return false;
                int count=*p++;
                if(!count||count>31||end-p<count)return false;
                while(count--){
                    int j=*p++;
                    if(j>=nv||modes[j]==255)return false;
                    fprintf(f," and value%d",j);
                }
            }
            fputc('\n',f);
            owner=nv;modes[nv++]=255;
        }else{
            if(p==end)return false;
            int k=*p++;if(k>=nv||modes[k]==255)return false;
            if(op==8){
                if(p==end||!*p||*p>32)return false;
                for(int reps=*p++;reps;--reps)fprintf(f,"        show read resource byte at value%d\n",k);
            }else if(op==4)fprintf(f,"        show read resource byte at value%d\n",k);
            else if(op==5&&nv<96){
                fprintf(f,"        create value%d of type borrowed %s set to value%d\n",nv,types[modes[k]],k);
                modes[nv++]=modes[k];
            }else return false;
        }
        if(ftell(f)>S1_SOURCE_MAX)return false;
    }
    fprintf(f,"        give back value%d\n",owner);*cursor=p;return !ferror(f);
}
