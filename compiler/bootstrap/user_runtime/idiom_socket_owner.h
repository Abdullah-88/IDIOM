#ifndef IDIOM_SOCKET_OWNER_H
#define IDIOM_SOCKET_OWNER_H
#include "idiom_tcp_stream.h"
static void r60_socket_error(void){
    idiom_rabi_raise("FileResourceFailure","TCP stream operation failed");
}
static void r60_connect(idiom_rabi_frame frame,size_t slot,int64_t port,idiom_rabi_owner *out){
    struct in_addr peer={.s_addr=htonl(INADDR_LOOPBACK)};
    if(port<1||port>65535||idiom_tcp_connect4(frame,slot,peer,(uint16_t)port,3000,out))r60_socket_error();
}
static int64_t r60_receive(idiom_rabi_owner owner){
    size_t n=0;unsigned char b;
    if(idiom_tcp_read_some(owner,&b,1,&n))r60_socket_error();
    return n?(int64_t)b:-1;
}
static void r60_send(idiom_rabi_owner owner,int64_t value){
    size_t n=0;unsigned char b=(unsigned char)value;
    if(value<0||value>255||idiom_tcp_write_all(owner,&b,1,&n)||n!=1)r60_socket_error();
}
#endif
