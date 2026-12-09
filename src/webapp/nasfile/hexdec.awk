BEGIN{
  h="0123456789abcdef";
  for(i=1;i<256;i++) T[substr(h,int(i/16)+1,1) substr(h,i%16+1,1)]=sprintf("%c",i);
}
{
  s="";
  for(j=1;j<=length($0);j+=2) s=s T[tolower(substr($0,j,2))];
  printf "%s", s
}
