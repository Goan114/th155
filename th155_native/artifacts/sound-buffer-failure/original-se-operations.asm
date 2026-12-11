Microsoft (R) COFF/PE Dumper Version 14.00.24210.0
Copyright (C) Microsoft Corporation.  All rights reserved.


Dump of file D:\Touhou-project\Game\th155-1.21b\th155.exe

File Type: EXECUTABLE IMAGE

  00475C40: 55                 push        ebp
  00475C41: 8B EC              mov         ebp,esp
  00475C43: 83 EC 18           sub         esp,18h
  00475C46: A1 24 8E 89 00     mov         eax,dword ptr ds:[00898E24h]
  00475C4B: 33 C5              xor         eax,ebp
  00475C4D: 89 45 FC           mov         dword ptr [ebp-4],eax
  00475C50: 80 7D 08 00        cmp         byte ptr [ebp+8],0
  00475C54: 56                 push        esi
  00475C55: 8B F1              mov         esi,ecx
  00475C57: 74 27              je          00475C80
  00475C59: 57                 push        edi
  00475C5A: 8B 7E 04           mov         edi,dword ptr [esi+4]
  00475C5D: 85 FF              test        edi,edi
  00475C5F: 74 1E              je          00475C7F
  00475C61: 8B 0F              mov         ecx,dword ptr [edi]
  00475C63: 85 C9              test        ecx,ecx
  00475C65: 74 18              je          00475C7F
  00475C67: 8B 01              mov         eax,dword ptr [ecx]
  00475C69: 8D 55 E8           lea         edx,[ebp-18h]
  00475C6C: 6A 00              push        0
  00475C6E: 6A 12              push        12h
  00475C70: 52                 push        edx
  00475C71: 51                 push        ecx
  00475C72: FF 50 14           call        dword ptr [eax+14h]
  00475C75: 8B 07              mov         eax,dword ptr [edi]
  00475C77: 6A 00              push        0
  00475C79: 50                 push        eax
  00475C7A: 8B 08              mov         ecx,dword ptr [eax]
  00475C7C: FF 51 34           call        dword ptr [ecx+34h]
  00475C7F: 5F                 pop         edi
  00475C80: 8B 46 14           mov         eax,dword ptr [esi+14h]
  00475C83: 8B 0D 04 B0 8D 00  mov         ecx,dword ptr ds:[008DB004h]
  00475C89: 83 C0 02           add         eax,2
  00475C8C: 3B C1              cmp         eax,ecx
  00475C8E: 73 1D              jae         00475CAD
  00475C90: 89 4E 14           mov         dword ptr [esi+14h],ecx
  00475C93: 8B 4E 04           mov         ecx,dword ptr [esi+4]
  00475C96: 85 C9              test        ecx,ecx
  00475C98: 74 13              je          00475CAD
  00475C9A: 8B 11              mov         edx,dword ptr [ecx]
  00475C9C: 85 D2              test        edx,edx
  00475C9E: 74 0D              je          00475CAD
  00475CA0: FF 71 0C           push        dword ptr [ecx+0Ch]
  00475CA3: 8B 02              mov         eax,dword ptr [edx]
  00475CA5: 6A 00              push        0
  00475CA7: 6A 00              push        0
  00475CA9: 52                 push        edx
  00475CAA: FF 50 30           call        dword ptr [eax+30h]
  00475CAD: 8B 4D FC           mov         ecx,dword ptr [ebp-4]
  00475CB0: 33 CD              xor         ecx,ebp
  00475CB2: 5E                 pop         esi
  00475CB3: E8 97 B6 26 00     call        006E134F
  00475CB8: 8B E5              mov         esp,ebp
  00475CBA: 5D                 pop         ebp
  00475CBB: C2 04 00           ret         4
  00475CBE: CC                 int         3

  Summary

      387000 .text

Microsoft (R) COFF/PE Dumper Version 14.00.24210.0
Copyright (C) Microsoft Corporation.  All rights reserved.


Dump of file D:\Touhou-project\Game\th155-1.21b\th155.exe

File Type: EXECUTABLE IMAGE

  0056A110: 55                 push        ebp
  0056A111: 8B EC              mov         ebp,esp
  0056A113: F3 0F 10 4D 08     movss       xmm1,dword ptr [ebp+8]
  0056A118: 0F 57 C0           xorps       xmm0,xmm0
  0056A11B: F3 0F 5D 0D 04 CD  minss       xmm1,dword ptr ds:[0084CD04h]
            84 00
  0056A123: 0F 2F C1           comiss      xmm0,xmm1
  0056A126: 77 03              ja          0056A12B
  0056A128: 0F 28 C1           movaps      xmm0,xmm1
  0056A12B: 56                 push        esi
  0056A12C: 8B 71 04           mov         esi,dword ptr [ecx+4]
  0056A12F: F3 0F 11 41 0C     movss       dword ptr [ecx+0Ch],xmm0
  0056A134: 85 F6              test        esi,esi
  0056A136: 74 57              je          0056A18F
  0056A138: F3 0F 10 49 10     movss       xmm1,dword ptr [ecx+10h]
  0056A13D: 8B 36              mov         esi,dword ptr [esi]
  0056A13F: F3 0F 59 C8        mulss       xmm1,xmm0
  0056A143: 85 F6              test        esi,esi
  0056A145: 74 48              je          0056A18F
  0056A147: F3 0F 10 05 30 CC  movss       xmm0,dword ptr ds:[0084CC30h]
            84 00
  0056A14F: 0F 2F C1           comiss      xmm0,xmm1
  0056A152: 72 11              jb          0056A165
  0056A154: 8B 06              mov         eax,dword ptr [esi]
  0056A156: B9 F0 D8 FF FF     mov         ecx,0FFFFD8F0h
  0056A15B: 51                 push        ecx
  0056A15C: 56                 push        esi
  0056A15D: FF 50 3C           call        dword ptr [eax+3Ch]
  0056A160: 5E                 pop         esi
  0056A161: 5D                 pop         ebp
  0056A162: C2 04 00           ret         4
  0056A165: 0F 28 C1           movaps      xmm0,xmm1
  0056A168: E8 11 90 1F 00     call        0076317E
  0056A16D: F3 0F 59 05 B8 CE  mulss       xmm0,dword ptr ds:[0084CEB8h]
            84 00
  0056A175: F3 0F 2C C8        cvttss2si   ecx,xmm0
  0056A179: 81 F9 F0 D8 FF FF  cmp         ecx,0FFFFD8F0h
  0056A17F: 7C D3              jl          0056A154
  0056A181: 33 C0              xor         eax,eax
  0056A183: 85 C9              test        ecx,ecx
  0056A185: 0F 4F C8           cmovg       ecx,eax
  0056A188: 8B 06              mov         eax,dword ptr [esi]
  0056A18A: 51                 push        ecx
  0056A18B: 56                 push        esi
  0056A18C: FF 50 3C           call        dword ptr [eax+3Ch]
  0056A18F: 5E                 pop         esi
  0056A190: 5D                 pop         ebp
  0056A191: C2 04 00           ret         4

  Summary

      387000 .text
