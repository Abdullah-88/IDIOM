/* Portable owner pipeline IR. The archive stores type variables, call targets
 * and operations. Local names and source text do not cross the boundary. */
static bool id82(const char *s){return r60_name(s)&&isalpha((unsigned char)*s);}
static bool token82(FILE *f,const char *name){
    if(!id82(name))return false;
    fputc((int)strlen(name),f);fputs(name,f);return !ferror(f);
}
#include "mixed83.h"
#include "branches85.h"
static bool encode82(FILE *out,const char *name,const char *src){
    char module[64],routine[64],type[64],current[64],result[64],count[64],check[64],rank[64],counter[64],rankType[64],operand[64];
    int n=0;
    if(sscanf(src,"module %63s contains\n    routine %63s of type calculation generic over %63s%n",
            module,routine,type,&n)!=3||!n||strcmp(routine,name)||!id82(module)||!id82(name)||!isupper((unsigned char)*type))return false;
    src+=n;
    if(strstr(src," of type borrowed "))return encodeMixed83(out,name,type,src);
    bool recursive=!strncmp(src," and ",5);
    n=0;
    if(recursive){
        if(sscanf(src," and %63s where %63s conforms to Resource and %63s conforms to Integer taking %63s of type %63s and %63s of type %63s giving back %63s implements%n",
                count,check,rank,current,operand,counter,rankType,result,&n)!=8||!n||
                strcmp(check,type)||strcmp(operand,type)||strcmp(rank,count)||strcmp(rankType,count)||!strcmp(count,type)||
                !isupper((unsigned char)*count)||!id82(counter)||!strcmp(current,counter))return false;
    }else if(sscanf(src," taking %63s of type %63s giving back %63s implements%n",current,operand,result,&n)!=3||
             !n||strcmp(operand,type))return false;
    if(strcmp(result,type)||!id82(current)||!token82(out,type))return false;
    src+=n;
    if(!recursive&&strstr(src,"if number of arguments ")){
        Path85 path={.used=1};strcpy(path.names[0],current);fputc(254,out);
        if(!encodePath85(out,&src,type,name,&path,0)||strcmp(src,"\n"))return false;
        fputc(1,out);return !ferror(out);
    }
    if(recursive){
        if(!token82(out,count))return false;
        char local[64],body[2048];
        if(sscanf(src," if %*s greater than 0 then create %63s",local)!=1||!id82(local)||
           !strcmp(local,counter)||!strcmp(local,current))return false;
        snprintf(body,sizeof body,"\n        if %s greater than 0 then\n            create %s of type %s set to %s taking %s and %s minus 1\n            give back %s\n        otherwise\n            give back %s\n",
                 counter,local,type,name,current,counter,local,current);
        if(strcmp(body,src))return false;
        fputc(3,out);
    }else{
        fputc(0,out);
        char seen[64][64];int used=0;
        strcpy(seen[used++],current);
        while(!strncmp(src,"\n        create ",16)){
            char target[64],next[64],arg[64];n=0;
            if(used==64||sscanf(src," create %63s of type %63s set to %63s taking %63s%n",next,operand,target,arg,&n)!=4||
               !n||strcmp(arg,current)||strcmp(operand,type)||!id82(next)||!strcmp(target,name))return false;
            for(int i=0;i<used;i++)if(!strcmp(next,seen[i]))return false;
            strcpy(seen[used++],next);strcpy(current,next);
            fputc(2,out);if(!token82(out,target))return false;
            src+=n;
        }
        char end[128];snprintf(end,sizeof end,"\n        give back %s\n",current);
        if(strcmp(src,end))return false;
    }
    fputc(1,out);return !ferror(out);
}
static bool readToken82(const unsigned char **p,const unsigned char *end,char *name){
    if(*p>=end)return false;
    size_t n=*(*p)++;
    if(!n||n>=64||n>(size_t)(end-*p))return false;
    memcpy(name,*p,n);name[n]=0;*p+=n;
    return strlen(name)==n&&id82(name);
}
static char *decode82(const char *raw,size_t size,const char *name){
    const char *body=raw+65;
    const char *sep=strstr(body,"\n\n");
    char header[96];snprintf(header,sizeof header,"IDIOM-BINARY-2 %s\n",name);
    if(!sep||strncmp(body,header,strlen(header))||memchr(body,0,(size_t)(sep-body)))return NULL;
    const unsigned char *p=(const unsigned char *)sep+2,*end=(const unsigned char *)raw+size;
    char type[64],count[64],callee[64];
    if(!readToken82(&p,end,type)||p>=end)return NULL;
    bool split=*p==254,mixed=*p==255,recursive=*p!=0&&!mixed&&!split;
    if(recursive){if(!readToken82(&p,end,count))return NULL;}else p++;
    char *result=NULL;size_t length=0;
    FILE *f=open_memstream(&result,&length);if(!f)return NULL;
    fwrite(raw,1,65,f);fprintf(f,"IDIOM-TEMPLATE-1 %s",name);
    const char *dep=strchr(body,'\n');fwrite(dep,1,(size_t)(sep+2-dep),f);
    fprintf(f,"module BinaryProvider contains\n    routine %s of type calculation generic over %s",name,type);
    if(split){
        fprintf(f," taking value0 of type %s giving back %s implements\n",type,type);
        int next=1;
        if(!decodePath85(f,&p,end,type,0,&next,0))goto fail;
    }else if(mixed){
        if(!decodeMixed83(f,type,&p,end))goto fail;
    }else if(recursive){
        if(p>=end||*p++!=3)goto fail;
        fprintf(f," and %s where %s conforms to Resource and %s conforms to Integer taking value0 of type %s and steps of type %s giving back %s implements\n"
                  "        if steps greater than 0 then\n            create value1 of type %s set to %s taking value0 and steps minus 1\n"
                  "            give back value1\n        otherwise\n            give back value0\n",
                count,type,count,type,count,type,type,name);
    }else{
        fprintf(f," taking value0 of type %s giving back %s implements\n",type,type);
        int slot=0;
        while(p<end&&*p==2){
            p++;if(!readToken82(&p,end,callee)||slot==63)goto fail;
            fprintf(f,"        create value%d of type %s set to %s taking value%d\n",slot+1,type,callee,slot);
            slot++;
        }
        fprintf(f,"        give back value%d\n",slot);
    }
    if(p>=end||*p++!=1||p!=end)goto fail;
    if(fclose(f)||length>S1_SOURCE_MAX){free(result);return NULL;}
    return result;
fail:
    fclose(f);free(result);return NULL;
}
