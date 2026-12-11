#include "include/screen.h"
#include "include/kb.h"
#include "include/string.h"
kmain()
{
       clearScreen();
       print("Willkommen in ADOS!\nMaximal 256 Zeichen pro Befehl.");
       while (1)
       {
                print("\n\nADOS> ");
                
                string ch = readStr();
                if(strEql(ch,"cmd"))
                {
                        print("\nDu bist schon drinne\n");
                }
                else if(strEql(ch,"clear"))
                {
                        clearScreen();
                }
                else
                {

                print("\nFalscher befehl.");

                }
                print("\n");
                     
       }
        
}