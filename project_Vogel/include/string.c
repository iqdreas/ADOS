

#include "string.h"
uint16 strlength(string ch)
{
    uint16 i = 0;
    while(ch[i]){i++;}
    return i;
}

uint8 strEql(string ch1,string ch2)
{
    
    uint16 size = strlength(ch1);
    if(size != strlength(ch2)) return 0;
    
    
    for(uint16 i = 0; i <size; i++){
        if(ch1[i] != ch2[i]) return 0;
    }
    return 1;
}

