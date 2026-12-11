Microsoft (R) COFF/PE Dumper Version 14.00.24210.0
Copyright (C) Microsoft Corporation.  All rights reserved.


Dump of file D:\Touhou-project\Game\th155-1.21b\th155.exe

File Type: EXECUTABLE IMAGE

  00569450: 55                 push        ebp
  00569451: 8B EC              mov         ebp,esp
  00569453: 83 EC 0C           sub         esp,0Ch
  00569456: 8B C1              mov         eax,ecx
  00569458: 56                 push        esi
  00569459: 8B 75 08           mov         esi,dword ptr [ebp+8]
  0056945C: 57                 push        edi
  0056945D: 8D 78 10           lea         edi,[eax+10h]
  00569460: 89 45 FC           mov         dword ptr [ebp-4],eax
  00569463: 8B 47 04           mov         eax,dword ptr [edi+4]
  00569466: 2B 07              sub         eax,dword ptr [edi]
  00569468: C1 F8 03           sar         eax,3
  0056946B: 3B C6              cmp         eax,esi
  0056946D: 77 0B              ja          0056947A
  0056946F: 8D 46 01           lea         eax,[esi+1]
  00569472: 8B CF              mov         ecx,edi
  00569474: 50                 push        eax
  00569475: E8 56 06 ED FF     call        00439AD0
  0056947A: 8B 07              mov         eax,dword ptr [edi]
  0056947C: 8D 14 F5 00 00 00  lea         edx,[esi*8+00000000h]
            00
  00569483: 89 55 08           mov         dword ptr [ebp+8],edx
  00569486: 83 3C 02 00        cmp         dword ptr [edx+eax],0
  0056948A: 75 79              jne         00569505
  0056948C: 53                 push        ebx
  0056948D: 8D 4D F4           lea         ecx,[ebp-0Ch]
  00569490: E8 CB 09 00 00     call        00569E60
  00569495: 8B 37              mov         esi,dword ptr [edi]
  00569497: 03 75 08           add         esi,dword ptr [ebp+8]
  0056949A: 8B 10              mov         edx,dword ptr [eax]
  0056949C: 8B 48 04           mov         ecx,dword ptr [eax+4]
  0056949F: C7 00 00 00 00 00  mov         dword ptr [eax],0
  005694A5: C7 40 04 00 00 00  mov         dword ptr [eax+4],0
            00
  005694AC: 83 C8 FF           or          eax,0FFFFFFFFh
  005694AF: 8B 5E 04           mov         ebx,dword ptr [esi+4]
  005694B2: 89 4E 04           mov         dword ptr [esi+4],ecx
  005694B5: 89 16              mov         dword ptr [esi],edx
  005694B7: 85 DB              test        ebx,ebx
  005694B9: 74 23              je          005694DE
  005694BB: F0 0F C1 43 04     lock xadd   dword ptr [ebx+4],eax
  005694C0: 75 19              jne         005694DB
  005694C2: 8B 03              mov         eax,dword ptr [ebx]
  005694C4: 8B CB              mov         ecx,ebx
  005694C6: FF 10              call        dword ptr [eax]
  005694C8: 83 C9 FF           or          ecx,0FFFFFFFFh
  005694CB: 8B C1              mov         eax,ecx
  005694CD: F0 0F C1 43 08     lock xadd   dword ptr [ebx+8],eax
  005694D2: 75 07              jne         005694DB
  005694D4: 8B 03              mov         eax,dword ptr [ebx]
  005694D6: 8B CB              mov         ecx,ebx
  005694D8: FF 50 04           call        dword ptr [eax+4]
  005694DB: 83 C8 FF           or          eax,0FFFFFFFFh
  005694DE: 8B 75 F8           mov         esi,dword ptr [ebp-8]
  005694E1: 5B                 pop         ebx
  005694E2: 85 F6              test        esi,esi
  005694E4: 74 1F              je          00569505
  005694E6: F0 0F C1 46 04     lock xadd   dword ptr [esi+4],eax
  005694EB: 75 18              jne         00569505
  005694ED: 8B 06              mov         eax,dword ptr [esi]
  005694EF: 8B CE              mov         ecx,esi
  005694F1: FF 10              call        dword ptr [eax]
  005694F3: 83 C9 FF           or          ecx,0FFFFFFFFh
  005694F6: F0 0F C1 4E 08     lock xadd   dword ptr [esi+8],ecx
  005694FB: 49                 dec         ecx
  005694FC: 75 07              jne         00569505
  005694FE: 8B 06              mov         eax,dword ptr [esi]
  00569500: 8B CE              mov         ecx,esi
  00569502: FF 50 04           call        dword ptr [eax+4]
  00569505: 8B 17              mov         edx,dword ptr [edi]
  00569507: 03 55 08           add         edx,dword ptr [ebp+8]
  0056950A: 8B 4D FC           mov         ecx,dword ptr [ebp-4]
  0056950D: 83 C1 1C           add         ecx,1Ch
  00569510: 5F                 pop         edi
  00569511: 8B 02              mov         eax,dword ptr [edx]
  00569513: 5E                 pop         esi
  00569514: 89 48 1C           mov         dword ptr [eax+1Ch],ecx
  00569517: 8B 0A              mov         ecx,dword ptr [edx]
  00569519: 8B 45 0C           mov         eax,dword ptr [ebp+0Ch]
  0056951C: 89 41 0C           mov         dword ptr [ecx+0Ch],eax
  0056951F: 8B E5              mov         esp,ebp
  00569521: 5D                 pop         ebp
  00569522: C2 08 00           ret         8
  00569525: CC                 int         3

  Summary

      387000 .text
