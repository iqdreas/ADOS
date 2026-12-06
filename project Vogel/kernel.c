#include "include/kb.h"
#include "include/string.h"
#include "include/screen.h"

kmain(){
    clearScreen();
    print("Hallo zu ADOS!");
    while(1)
    {
        print("\n\nADOS> ");
        string ch = readStr();
        if(strEql(ch, "cmd"))
        {
            print("\n\nDu bist schon drinne.");
        }
        else if(strEql(ch, "clear"))
        {
            clearScreen();
        }
        else{
            
            print("\n\nBefehl nicht gefunden.");
        }
        print("\n");
    }
    

}