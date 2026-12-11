Microsoft (R) COFF/PE Dumper Version 14.00.24210.0
Copyright (C) Microsoft Corporation.  All rights reserved.


Dump of file D:\Touhou-project\Game\th155-1.21b\th155.exe

File Type: EXECUTABLE IMAGE

  004376DA: 68 64 2A 84 00     push        842A64h
  004376DF: 8D 45 9C           lea         eax,[ebp-64h]
  004376E2: C7 45 9C 00 00 00  mov         dword ptr [ebp-64h],0
            00
  004376E9: 57                 push        edi
  004376EA: 50                 push        eax
  004376EB: E8 84 4B 2D 00     call        0070C274
  004376F0: 83 C4 0C           add         esp,0Ch
  004376F3: 83 7D 9C 00        cmp         dword ptr [ebp-64h],0
  004376F7: 0F 84 E4 01 00 00  je          004378E1
  004376FD: 83

  Summary

      387000 .text

Microsoft (R) COFF/PE Dumper Version 14.00.24210.0
Copyright (C) Microsoft Corporation.  All rights reserved.


Dump of file D:\Touhou-project\Game\th155-1.21b\th155.exe

File Type: EXECUTABLE IMAGE

  004378E1: FF 75 94           push        dword ptr [ebp-6Ch]
  004378E4: E8 77 9A 2A 00     call        006E1360
  004378E9: 8B 4D FC           mov         ecx,dword ptr [ebp-4]
  004378EC: 83 C4 04           add         esp,4
  004378EF: 33 CD              xor         ecx,ebp
  004378F1: B0 01              mov         al,1
  004378F3: 5F                 pop         edi
  004378F4: 5E                 pop         esi
  004378F5: 5B                 pop         ebx
  004378F6: E8 54 9A 2A 00     call        006E134F
  004378FB: 8B E5              mov         esp,ebp
  004378FD: 5D                 pop         ebp
  004378FE: C2 04 00           ret         4
  00437901: CC                 int         3

  Summary

      387000 .text
