Microsoft (R) COFF/PE Dumper Version 14.00.24210.0
Copyright (C) Microsoft Corporation.  All rights reserved.


Dump of file D:\Touhou-project\Game\th155-1.21b\th155.exe

File Type: EXECUTABLE IMAGE

  00423A70: 55                 push        ebp
  00423A71: 8B EC              mov         ebp,esp
  00423A73: 81 EC 98 00 00 00  sub         esp,98h
  00423A79: A1 24 8E 89 00     mov         eax,dword ptr ds:[00898E24h]
  00423A7E: 33 C5              xor         eax,ebp
  00423A80: 89 45 FC           mov         dword ptr [ebp-4],eax
  00423A83: 80 3D 03 AD 8D 00  cmp         byte ptr ds:[008DAD03h],0
            00
  00423A8A: 56                 push        esi
  00423A8B: 8B 75 08           mov         esi,dword ptr [ebp+8]
  00423A8E: 75 21              jne         00423AB1
  00423A90: FF 75 14           push        dword ptr [ebp+14h]
  00423A93: FF 75 10           push        dword ptr [ebp+10h]
  00423A96: FF 75 0C           push        dword ptr [ebp+0Ch]
  00423A99: 56                 push        esi
  00423A9A: FF 15 6C 84 78 00  call        dword ptr ds:[0078846Ch]
  00423AA0: 5E                 pop         esi
  00423AA1: 8B 4D FC           mov         ecx,dword ptr [ebp-4]
  00423AA4: 33 CD              xor         ecx,ebp
  00423AA6: E8 A4 D8 2B 00     call        006E134F
  00423AAB: 8B E5              mov         esp,ebp
  00423AAD: 5D                 pop         ebp
  00423AAE: C2 14 00           ret         14h
  00423AB1: 8B 45 0C           mov         eax,dword ptr [ebp+0Ch]
  00423AB4: 3D 04 01 00 00     cmp         eax,104h
  00423AB9: 0F 87 40 01 00 00  ja          00423BFF
  00423ABF: 0F 84 0E 01 00 00  je          00423BD3
  00423AC5: 83 F8 12           cmp         eax,12h
  00423AC8: 0F 87 AC 00 00 00  ja          00423B7A
  00423ACE: 0F 84 2C 02 00 00  je          00423D00
  00423AD4: 8B C8              mov         ecx,eax
  00423AD6: 83 E9 01           sub         ecx,1
  00423AD9: 0F 84 21 02 00 00  je          00423D00
  00423ADF: 83 E9 01           sub         ecx,1
  00423AE2: 74 7B              je          00423B5F
  00423AE4: 83 E9 04           sub         ecx,4
  00423AE7: 0F 85 C7 02 00 00  jne         00423DB4
  00423AED: 39 4D 10           cmp         dword ptr [ebp+10h],ecx
  00423AF0: 0F 85 0A 02 00 00  jne         00423D00
  00423AF6: FF 15 5C 84 78 00  call        dword ptr ds:[0078845Ch]
  00423AFC: 68 90 00 00 00     push        90h
  00423B01: 8D 85 6C FF FF FF  lea         eax,[ebp+FFFFFF6Ch]
  00423B07: 6A 00              push        0
  00423B09: 50                 push        eax
  00423B0A: E8 11 72 2D 00     call        006FAD20
  00423B0F: 83 C4 0C           add         esp,0Ch
  00423B12: C7 85 68 FF FF FF  mov         dword ptr [ebp+FFFFFF68h],94h
            94 00 00 00
  00423B1C: 8D 85 68 FF FF FF  lea         eax,[ebp+FFFFFF68h]
  00423B22: 50                 push        eax
  00423B23: FF 15 54 81 78 00  call        dword ptr ds:[00788154h]
  00423B29: 8B 85 6C FF FF FF  mov         eax,dword ptr [ebp+FFFFFF6Ch]
  00423B2F: 83 F8 06           cmp         eax,6
  00423B32: 77 13              ja          00423B47
  00423B34: 0F 85 C6 01 00 00  jne         00423D00
  00423B3A: 83 BD 70 FF FF FF  cmp         dword ptr [ebp+FFFFFF70h],2
            02
  00423B41: 0F 82 B9 01 00 00  jb          00423D00
  00423B47: E8 A4 AE FE FF     call        0040E9F0
  00423B4C: 33 C0              xor         eax,eax
  00423B4E: 5E                 pop         esi
  00423B4F: 8B 4D FC           mov         ecx,dword ptr [ebp-4]
  00423B52: 33 CD              xor         ecx,ebp
  00423B54: E8 F6 D7 2B 00     call        006E134F
  00423B59: 8B E5              mov         esp,ebp
  00423B5B: 5D                 pop         ebp
  00423B5C: C2 14 00           ret         14h
  00423B5F: 6A 00              push        0
  00423B61: FF 15 00 84 78 00  call        dword ptr ds:[00788400h]
  00423B67: 33 C0              xor         eax,eax
  00423B69: 5E                 pop         esi
  00423B6A: 8B 4D FC           mov         ecx,dword ptr [ebp-4]
  00423B6D: 33 CD              xor         ecx,ebp
  00423B6F: E8 DB D7 2B 00     call        006E134F
  00423B74: 8B E5              mov         esp,ebp
  00423B76: 5D                 pop         ebp
  00423B77: C2 14 00           ret         14h
  00423B7A: 8B C8              mov         ecx,eax
  00423B7C: 83 E9 1C           sub         ecx,1Ch
  00423B7F: 0F 84 7B 01 00 00  je          00423D00
  00423B85: 83 E9 6A           sub         ecx,6Ah
  00423B88: 74 28              je          00423BB2
  00423B8A: 83 E9 7A           sub         ecx,7Ah
  00423B8D: 0F 84 6D 01 00 00  je          00423D00
  00423B93: FF 75 14           push        dword ptr [ebp+14h]
  00423B96: FF 75 10           push        dword ptr [ebp+10h]
  00423B99: 50                 push        eax
  00423B9A: 56                 push        esi
  00423B9B: FF 15 6C 84 78 00  call        dword ptr ds:[0078846Ch]
  00423BA1: 5E                 pop         esi
  00423BA2: 8B 4D FC           mov         ecx,dword ptr [ebp-4]
  00423BA5: 33 CD              xor         ecx,ebp
  00423BA7: E8 A3 D7 2B 00     call        006E134F
  00423BAC: 8B E5              mov         esp,ebp
  00423BAE: 5D                 pop         ebp
  00423BAF: C2 14 00           ret         14h
  00423BB2: 56                 push        esi
  00423BB3: FF 75 10           push        dword ptr [ebp+10h]
  00423BB6: 68 86 00 00 00     push        86h
  00423BBB: 56                 push        esi
  00423BBC: FF 15 6C 84 78 00  call        dword ptr ds:[0078846Ch]
  00423BC2: 5E                 pop         esi
  00423BC3: 8B 4D FC           mov         ecx,dword ptr [ebp-4]
  00423BC6: 33 CD              xor         ecx,ebp
  00423BC8: E8 82 D7 2B 00     call        006E134F
  00423BCD: 8B E5              mov         esp,ebp
  00423BCF: 5D                 pop         ebp
  00423BD0: C2 14 00           ret         14h
  00423BD3: 83 7D 10 73        cmp         dword ptr [ebp+10h],73h
  00423BD7: 0F 85 23 01 00 00  jne         00423D00
  00423BDD: FF 75 14           push        dword ptr [ebp+14h]
  00423BE0: 6A 73              push        73h
  00423BE2: 68 04 01 00 00     push        104h
  00423BE7: 56                 push        esi
  00423BE8: FF 15 6C 84 78 00  call        dword ptr ds:[0078846Ch]
  00423BEE: 5E                 pop         esi
  00423BEF: 8B 4D FC           mov         ecx,dword ptr [ebp-4]
  00423BF2: 33 CD              xor         ecx,ebp
  00423BF4: E8 56 D7 2B 00     call        006E134F
  00423BF9: 8B E5              mov         esp,ebp
  00423BFB: 5D                 pop         ebp
  00423BFC: C2 14 00           ret         14h
  00423BFF: 3D 00 02 00 00     cmp         eax,200h
  00423C04: 0F 87 98 01 00 00  ja          00423DA2
  00423C0A: 0F 84 B4 00 00 00  je          00423CC4
  00423C10: 8B C8              mov         ecx,eax
  00423C12: 81 E9 05 01 00 00  sub         ecx,105h
  00423C18: 0F 84 E2 00 00 00  je          00423D00
  00423C1E: 83 E9 0D           sub         ecx,0Dh
  00423C21: 74 6F              je          00423C92
  00423C23: 83 E9 01           sub         ecx,1
  00423C26: 0F 85 88 01 00 00  jne         00423DB4
  00423C2C: 83 7D 10 01        cmp         dword ptr [ebp+10h],1
  00423C30: 0F 85 CA 00 00 00  jne         00423D00
  00423C36: A1 10 AD 8D 00     mov         eax,dword ptr ds:[008DAD10h]
  00423C3B: 48                 dec         eax
  00423C3C: A3 10 AD 8D 00     mov         dword ptr ds:[008DAD10h],eax
  00423C41: 85 C0              test        eax,eax
  00423C43: 0F 8F B7 00 00 00  jg          00423D00
  00423C49: 68 04 AF 89 00     push        89AF04h
  00423C4E: FF 15 F0 83 78 00  call        dword ptr ds:[007883F0h]
  00423C54: 68 04 AF 89 00     push        89AF04h
  00423C59: 56                 push        esi
  00423C5A: FF 15 58 84 78 00  call        dword ptr ds:[00788458h]
  00423C60: 6A 01              push        1
  00423C62: 56                 push        esi
  00423C63: FF 15 A0 84 78 00  call        dword ptr ds:[007884A0h]
  00423C69: 6A 00              push        0
  00423C6B: FF 15 EC 83 78 00  call        dword ptr ds:[007883ECh]
  00423C71: 8B 35 F4 83 78 00  mov         esi,dword ptr ds:[007883F4h]
  00423C77: 6A 00              push        0
  00423C79: FF D6              call        esi
  00423C7B: 85 C0              test        eax,eax
  00423C7D: 7F F8              jg          00423C77
  00423C7F: 33 C0              xor         eax,eax
  00423C81: 5E                 pop         esi
  00423C82: 8B 4D FC           mov         ecx,dword ptr [ebp-4]
  00423C85: 33 CD              xor         ecx,ebp
  00423C87: E8 C3 D6 2B 00     call        006E134F
  00423C8C: 8B E5              mov         esp,ebp
  00423C8E: 5D                 pop         ebp
  00423C8F: C2 14 00           ret         14h
  00423C92: 8B 4D 10           mov         ecx,dword ptr [ebp+10h]
  00423C95: 8B C1              mov         eax,ecx
  00423C97: 2D 40 F1 00 00     sub         eax,0F140h
  00423C9C: 74 62              je          00423D00
  00423C9E: 83 E8 30           sub         eax,30h
  00423CA1: 74 5D              je          00423D00
  00423CA3: FF 75 14           push        dword ptr [ebp+14h]
  00423CA6: 51                 push        ecx
  00423CA7: 68 12 01 00 00     push        112h
  00423CAC: 56                 push        esi
  00423CAD: FF 15 6C 84 78 00  call        dword ptr ds:[0078846Ch]
  00423CB3: 5E                 pop         esi
  00423CB4: 8B 4D FC           mov         ecx,dword ptr [ebp-4]
  00423CB7: 33 CD              xor         ecx,ebp
  00423CB9: E8 91 D6 2B 00     call        006E134F
  00423CBE: 8B E5              mov         esp,ebp
  00423CC0: 5D                 pop         ebp
  00423CC1: C2 14 00           ret         14h
  00423CC4: 8B 45 14           mov         eax,dword ptr [ebp+14h]
  00423CC7: 53                 push        ebx
  00423CC8: 57                 push        edi
  00423CC9: 0F BF F8           movsx       edi,ax
  00423CCC: C1 E8 10           shr         eax,10h
  00423CCF: 83 3D 10 AD 8D 00  cmp         dword ptr ds:[008DAD10h],0
            00
  00423CD6: 0F BF D8           movsx       ebx,ax
  00423CD9: 0F 8F B4 00 00 00  jg          00423D93
  00423CDF: E8 0C AD FE FF     call        0040E9F0
  00423CE4: 84 C0              test        al,al
  00423CE6: 74 2B              je          00423D13
  00423CE8: 6A 00              push        0
  00423CEA: FF 15 EC 83 78 00  call        dword ptr ds:[007883ECh]
  00423CF0: 8B 35 F4 83 78 00  mov         esi,dword ptr ds:[007883F4h]
  00423CF6: 6A 00              push        0
  00423CF8: FF D6              call        esi
  00423CFA: 85 C0              test        eax,eax
  00423CFC: 7F F8              jg          00423CF6
  00423CFE: 5F                 pop         edi
  00423CFF: 5B                 pop         ebx
  00423D00: 33 C0              xor         eax,eax
  00423D02: 5E                 pop         esi
  00423D03: 8B 4D FC           mov         ecx,dword ptr [ebp-4]
  00423D06: 33 CD              xor         ecx,ebp
  00423D08: E8 42 D6 2B 00     call        006E134F
  00423D0D: 8B E5              mov         esp,ebp
  00423D0F: 5D                 pop         ebp
  00423D10: C2 14 00           ret         14h
  00423D13: A1 04 AF 89 00     mov         eax,dword ptr ds:[0089AF04h]
  00423D18: 2B C7              sub         eax,edi
  00423D1A: 99                 cdq
  00423D1B: 33 C2              xor         eax,edx
  00423D1D: 2B C2              sub         eax,edx
  00423D1F: 83 F8 0A           cmp         eax,0Ah
  00423D22: 7D 29              jge         00423D4D
  00423D24: A1 08 AF 89 00     mov         eax,dword ptr ds:[0089AF08h]
  00423D29: 2B C3              sub         eax,ebx
  00423D2B: 99                 cdq
  00423D2C: 33 C2              xor         eax,edx
  00423D2E: 2B C2              sub         eax,edx
  00423D30: 83 F8 0A           cmp         eax,0Ah
  00423D33: 7D 18              jge         00423D4D
  00423D35: 6A 00              push        0
  00423D37: FF 15 EC 83 78 00  call        dword ptr ds:[007883ECh]
  00423D3D: 8B 35 F4 83 78 00  mov         esi,dword ptr ds:[007883F4h]
  00423D43: 6A 00              push        0
  00423D45: FF D6              call        esi
  00423D47: 85 C0              test        eax,eax
  00423D49: 7F F8              jg          00423D43
  00423D4B: EB B1              jmp         00423CFE
  00423D4D: 6A 00              push        0
  00423D4F: 6A 64              push        64h
  00423D51: 6A 01              push        1
  00423D53: 56                 push        esi
  00423D54: FF 15 64 84 78 00  call        dword ptr ds:[00788464h]
  00423D5A: 68 00 7F 00 00     push        7F00h
  00423D5F: 6A FA              push        0FFFFFFFAh
  00423D61: 56                 push        esi
  00423D62: FF 15 68 84 78 00  call        dword ptr ds:[00788468h]
  00423D68: 50                 push        eax
  00423D69: FF 15 54 84 78 00  call        dword ptr ds:[00788454h]
  00423D6F: 50                 push        eax
  00423D70: FF 15 EC 83 78 00  call        dword ptr ds:[007883ECh]
  00423D76: 8B 35 F4 83 78 00  mov         esi,dword ptr ds:[007883F4h]
  00423D7C: C7 05 10 AD 8D 00  mov         dword ptr ds:[008DAD10h],0Ah
            0A 00 00 00
  00423D86: 6A 01              push        1
  00423D88: FF D6              call        esi
  00423D8A: 85 C0              test        eax,eax
  00423D8C: 78 F8              js          00423D86
  00423D8E: E9 6B FF FF FF     jmp         00423CFE
  00423D93: C7 05 10 AD 8D 00  mov         dword ptr ds:[008DAD10h],0Ah
            0A 00 00 00
  00423D9D: E9 5C FF FF FF     jmp         00423CFE
  00423DA2: 3D 82 02 00 00     cmp         eax,282h
  00423DA7: 0F 84 53 FF FF FF  je          00423D00
  00423DAD: 3D 65 04 00 00     cmp         eax,465h
  00423DB2: 74 1F              je          00423DD3
  00423DB4: FF 75 14           push        dword ptr [ebp+14h]
  00423DB7: FF 75 10           push        dword ptr [ebp+10h]
  00423DBA: 50                 push        eax
  00423DBB: 56                 push        esi
  00423DBC: FF 15 6C 84 78 00  call        dword ptr ds:[0078846Ch]
  00423DC2: 5E                 pop         esi
  00423DC3: 8B 4D FC           mov         ecx,dword ptr [ebp-4]
  00423DC6: 33 CD              xor         ecx,ebp
  00423DC8: E8 82 D5 2B 00     call        006E134F

  Summary

      387000 .text
