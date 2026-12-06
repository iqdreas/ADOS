#ifndef STRING_H
#define STRING_H

#include "types.h"
uint16 strlength(string ch)
{
    uint16 i = 1;
    while(ch[i++]);
    return --i;
}

uint8 strEql(string ch1,string ch2)
{
    uint8 ret = 1;
    uint8 size = strlength(ch1);
    if(size != strlength(ch2)) ret = 0;
    else{
        uint8 i =0;
        for(i;i<=size;i++){
            if(ch1[i] != ch2[i]) ret = 0;
        }
    }
    return ret;
}
#endif
