/* A short postfix selector lives in the compiler's existing 64-byte lock key.
   Every operand reduces modulo the pool size before arithmetic. */
typedef struct {
    const char *p;
    char code[48];
    int size,minimum;
} Selector93;
static bool selector93(Selector93 *q,int prec,int depth){
    if(depth>24||q->size>=46)return false;
    if(*q->p=='('){
        q->p++;
        if(!selector93(q,0,depth+1)||*q->p!=')')return false;
        q->p++;
    }else{
        const char *prefix="integer from argument at index ";
        bool input=!strncmp(q->p,prefix,strlen(prefix));
        if(input)q->p+=strlen(prefix);
        size_t n=strspn(q->p,"0123456789");
        if(!n||n>8||q->size+n+2>=sizeof q->code)return false;
        char digits[9]={0};
        memcpy(digits,q->p,n);q->p+=n;
        int v=atoi(digits);
        if(input){
            if(idiom_r_r86_selection(false,v,true,true)<0)return false;
            if(q->minimum<=v)q->minimum=v+1;
        }
        q->size+=sprintf(q->code+q->size,"%c%d,",input?'a':'c',v);
    }
    for(;;){
        char op=!strncmp(q->p," plus ",6)?'+':!strncmp(q->p," minus ",7)?'-':!strncmp(q->p," times ",7)?'*':0;
        int power=op=='*'?2:1;
        if(!op||power<prec)return true;
        q->p+=op=='+'?6:7;
        if(!selector93(q,power+1,depth+1)||q->size>=46)return false;
        q->code[q->size++]=op;
        q->code[q->size]=0;
    }
}
