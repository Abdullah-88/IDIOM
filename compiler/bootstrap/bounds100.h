/* Read R99 postorder arithmetic without executing a provider or invoking Python. */
static int bound100=-1;
static int evaluate100(const char *path,int count,char **bindings){
    if(count<0||count>1024)return -1;
    size_t len=0;
    unsigned char *p=(unsigned char*)e3b_read_file(path,8192,&len,false,false);
    int result=-1,stack[2731],sp=0,values[1024];
    bool used[1024]={0};
    if(!p||len<42||memcmp(p,"IDEX99",7))goto done;
    len-=32;
    char digest[65],hex[]="0123456789abcdef";
    e3b_digest((char*)p,len,digest);
    for(int i=0;i<32;i++)
        if(digest[2*i]!=hex[p[len+i]>>4]||digest[2*i+1]!=hex[p[len+i]&15])goto done;
    for(int j=0;j<count;j++){
        size_t n=strspn(bindings[j],"0123456789");
        if(!n||n>4||bindings[j][n])goto done;
        values[j]=atoi(bindings[j]);
    }
    for(size_t i=7;i<len;){
        int op=p[i++],x;
        if(op<2){
            if(len-i<2)goto done;
            x=p[i]*256+p[i+1];i+=2;
            if(op){
                if(x>=count)goto done;
                used[x]=true;x=values[x];
            }
        }else{
            if(sp<2||op>7)goto done;
            int b=stack[--sp];
            int a=stack[--sp];
            if(op<=4)x=op==2?a+b:op==3?a-b:a*b;
            else if(op==7){
                x=1;
                while(b){
                    if(b&1){x*=a;if(x>9999)goto done;}
                    b/=2;
                    if(b){a*=a;if(a>9999)goto done;}
                }
            }else{
                if(!b)goto done;
                x=op==5?a/b:a%b;
            }
        }
        if(x<0||x>9999||sp>=2731)goto done;
        stack[sp++]=x;
    }
    for(int j=0;j<count;j++)if(!used[j])goto done;
    if(sp==1)result=stack[0];
done:
    free(p);return result;
}
static bool instantiate100(char *raw,size_t *n){
    if(bound100<0)return true;
    if(!raw||memchr(raw,0,*n))return false;
    char *p=strstr(raw," BOUND then\n");
    if(!p||strstr(p+1," BOUND then\n"))return false;
    char digits[6];
    int width=snprintf(digits,sizeof digits,"%d",bound100);
    p++;
    memcpy(p,digits,width);
    memmove(p+width,p+5,strlen(p+5)+1);
    *n-=5-width;
    return true;
}
