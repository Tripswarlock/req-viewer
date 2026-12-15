using System;
using System.Collections.Generic;
using System.Linq;
using System.Text;
using System.IO;
using System.Reflection;
using System.Net;

class Request {
    public string Raw, Text, Format;
    public List<Tuple<string,string>> Details=new List<Tuple<string,string>>();
    public string DetailText {
        get {return "Технические данные\r\n"+String.Join("\r\n",Details.Select(r=>r.Item1+": "+r.Item2));}
    }
    public List<Tuple<string,List<Tuple<string,string>>>> Groups = new List<Tuple<string,List<Tuple<string,string>>>>();
    static Dictionary<string,string> labels = new Dictionary<string,string>();
    static Dictionary<string,string> shortNames = new Dictionary<string,string>();
    static List<string> order = new List<string>();
    static Request(){
        using(var rd=new StreamReader(Assembly.GetExecutingAssembly().GetManifestResourceStream("labels.tsv"))){
            string s;
            while((s=rd.ReadLine())!=null){
                if(s.Length==0)continue;
                var pair=s.Split('\t');
                labels.Add(pair[0],pair[1]);
                if(pair.Length>2)shortNames.Add(pair[0],pair[2]);
                order.Add(pair[0]);
            }
        }
    }
    static string Label(string k){return labels.ContainsKey(k)?labels[k]:k;}
    static string SubjectLabel(string k,bool technical=false){
        string code=shortNames.ContainsKey(k)?shortNames[k]:"OID."+k;
        if(!labels.ContainsKey(k))return code;
        return technical?code+" · "+labels[k]:labels[k]+" ("+code+")";
    }
    static void Check(bool ok){if(!ok)throw new FormatException();}
    class Node {
        public int tag;
        public byte[] v,header;
        public Node(int t,byte[] b){tag=t;v=b;}
        public List<Node> Kids(int expected=48){
            Check(tag==expected);
            var nodes=new List<Node>();
            int i=0;
            while(i<v.Length){
                Check(i+2<=v.Length && nodes.Count<1024);
                int start=i;
                int t=v[i++],n=v[i++];
                if(n>=128){
                    int len=n-128;
                    Check(len>0 && len<=4 && i+len<=v.Length);
                    n=0;
                    while(len-->0)n=n*256+v[i++];
                    Check(n>=128);
                }
                Check(n<=v.Length-i);
                byte[] sub=new byte[n];
                Buffer.BlockCopy(v,i,sub,0,n);
                var header=new byte[i-start];
                Buffer.BlockCopy(v,start,header,0,header.Length);
                nodes.Add(new Node(t,sub){header=header});
                i+=n;
            }
            return nodes;
        }
        public string Oid(){
            Check(tag==6 && v.Length>0 && v.Length<=128 && v.Last()<128);
            var parts=new List<long>();
            long x=0;
            foreach(byte c in v){
                Check(x<(1L<<55));
                x=x*128+(c&127);
                if(c>=128)continue;
                if(parts.Count==0){
                    long first=Math.Min(x/40,2);
                    parts.Add(first);x-=first*40;
                }
                parts.Add(x);x=0;
            }
            return String.Join(".",parts);
        }
        public string Value(){
            Encoding enc;
            switch(tag){
                case 12:enc=Encoding.UTF8;break;
                case 18:case 19:case 22:case 26:enc=Encoding.ASCII;break;
                case 20:enc=Encoding.GetEncoding(1251);break;
                case 28:enc=new UTF32Encoding(true,false);break;
                case 30:enc=Encoding.BigEndianUnicode;break;
                default:return Hex(v);
            }
            return new string(enc.GetString(v).Select(c=>c<' ' || (c>=0x202a && c<=0x202e)?' ':c).ToArray());
        }
    }
    static Node Single(byte[] b){
        var a=new Node(48,b).Kids();Check(a.Count==1);return a[0];
    }
    static string Hex(byte[] b){return BitConverter.ToString(b).Replace("-","");}
    static string Bytes(byte[] b){return BitConverter.ToString(b).Replace('-',' ');}
    static string Period(Node n){
        string s=Encoding.ASCII.GetString(n.v);
        DateTime dt;
        if(DateTime.TryParseExact(s,"yyyyMMddHHmmss'Z'",System.Globalization.CultureInfo.InvariantCulture,System.Globalization.DateTimeStyles.None,out dt))
            s=dt.ToString("dd.MM.yyyy HH:mm:ss 'UTC'",System.Globalization.CultureInfo.InvariantCulture);
        return (n.tag==128?"с ":"по ")+s;
    }
    static string AltName(Node n){
        return n.tag==135?new IPAddress(n.v).ToString():(n.tag==129||n.tag==130||n.tag==134)?new Node(22,n.v).Value():Hex(n.v);
    }
    void ExtensionRows(string k,Node node,string value){
        if(k=="2.5.29.17"){
            foreach(var n in node.Kids()){
                string kind=n.tag==129?"E-mail":n.tag==130?"DNS":n.tag==134?"URI":n.tag==135?"IP":"Имя";
                Details.Add(Tuple.Create("SAN · "+kind,AltName(n)));
            }
        }else if(k=="2.5.29.37"){
            foreach(var n in node.Kids())Details.Add(Tuple.Create("EKU · "+Label(n.Oid()),n.Oid()));
        }else if(k=="2.5.29.15" || k=="2.5.29.32" || k=="2.5.29.16"){
            foreach(string item in value.Split(new[]{", "},StringSplitOptions.RemoveEmptyEntries))
                Details.Add(Tuple.Create(Label(k),item));
        }else if(labels.ContainsKey(k))Details.Add(Tuple.Create(Label(k),value));
    }
    static string Extension(string k,Node v){
        switch(k){
            case "2.5.29.15":
                var usage=new[]{"Цифровая подпись","Неотказуемость","Шифрование ключей","Шифрование данных","Согласование ключей","Подпись сертификатов","Подпись списков отзыва","Только шифрование","Только расшифрование"};
                return String.Join(", ",usage.Where((s,i)=>1+i/8<v.v.Length && (v.v[1+i/8]&(128>>(i%8)))!=0));
            case "2.5.29.37":return String.Join(", ",v.Kids().Select(n=>Label(n.Oid())));
            case "2.5.29.32":return String.Join(", ",v.Kids().Select(n=>n.Kids()[0].Oid()));
            case "2.5.29.16":return String.Join(", ",v.Kids().Select(Period));
            case "2.5.29.17":return String.Join(", ",v.Kids().Select(AltName));
            default:return v.Value();
        }
    }
    void Parse(byte[] b){
        var root=Single(b).Kids();
        Check(root.Count==3 && root[2].tag==3 && root[2].v.Length>1);
        var parts=root[0].Kids();
        Check((parts.Count==3 || parts.Count==4) && parts[0].tag==2 && parts[0].v.Length==1 && parts[0].v[0]==0);
        var key=parts[2].Kids();Check(key.Count==2 && key[1].tag==3 && key[1].v.Length>1 && key[1].v[0]<8);
        var owner=new List<Tuple<string,string>>();
        foreach(var group in parts[1].Kids())
            foreach(var pair in group.Kids(49)){
                var values=pair.Kids();Check(values.Count==2 && owner.Count<150);
                owner.Add(Tuple.Create(values[0].Oid(),values[1].Value()));
            }
        var tech=new List<Tuple<string,string>>();
        var alg=key[0].Kids();
        string keyOid=alg[0].Oid(),sigOid=root[1].Kids()[0].Oid();
        tech.Add(Tuple.Create("Алгоритм ключа",Label(keyOid)));
        tech.Add(Tuple.Create("Алгоритм подписи",Label(sigOid)));
        Details.Add(Tuple.Create("Формат","PKCS #10  ·  "+Format));
        Details.Add(Tuple.Create("Версия запроса","V1"));
        Details.Add(Tuple.Create("Subject",owner.Count==0?"Не указан":String.Join(", ",owner.Select(t=>t.Item1+"="+t.Item2))));
        Details.AddRange(owner.Select(t=>Tuple.Create(SubjectLabel(t.Item1,true),t.Item2)).OrderBy(t=>t.Item1.Split(' ')[0],StringComparer.Ordinal));
        Details.Add(Tuple.Create("OID алгоритма ключа",keyOid));
        Details.Add(Tuple.Create("OID алгоритма подписи",sigOid));
        Details.Add(Tuple.Create("Длина поля ключа",((key[1].v.Length-1)*8-key[1].v[0])+" бит (BIT STRING)"));
        Details.Add(Tuple.Create("Параметры ключа (HEX)",alg.Count>1?Bytes(alg[1].header.Concat(alg[1].v).ToArray()):"Отсутствуют"));
        if(parts.Count==4)foreach(var attr in parts[3].Kids(160)){
            var values=attr.Kids();Check(values.Count==2);
            if(values[0].Oid()!="1.2.840.113549.1.9.14")continue;
            Details.Add(Tuple.Create("OID запроса расширений",values[0].Oid()));
            foreach(var ext in values[1].Kids(49)[0].Kids()){
                var fields=ext.Kids();Check(fields.Count>=2 && tech.Count<100);
                string k=fields[0].Oid(),value;
                byte[] data=fields.Last().v;
                try{
                    var node=Single(data);
                    value=Extension(k,node);
                    ExtensionRows(k,node,value);
                }
                catch(FormatException){value=Hex(data);}
                catch(ArgumentException){value=Hex(data);}
                tech.Add(Tuple.Create(Label(k),value));
                string title=labels.ContainsKey(k)?Label(k)+" · "+k:k;
                Details.Add(Tuple.Create(title+" (HEX)",Bytes(data)));
                Check(Details.Count<=1024);
            }
        }
        Details.Add(Tuple.Create("Открытый ключ (HEX)",BitConverter.ToString(key[1].v,1).Replace('-',' ')));
        if(owner.Count>0)Groups.Add(Tuple.Create("Владелец",owner.OrderBy(t=>labels.ContainsKey(t.Item1)?order.IndexOf(t.Item1):999).Select(t=>Tuple.Create(SubjectLabel(t.Item1),t.Item2)).ToList()));
        Groups.Add(Tuple.Create("Запрос и расширения",tech));
        Check(Groups.Sum(g=>g.Item2.Sum(r=>r.Item1.Length+r.Item2.Length))<131072 && Details.Sum(r=>r.Item1.Length+r.Item2.Length)<524288);
        Text=String.Join("\r\n\r\n",Groups.Select(g=>g.Item1+"\r\n"+String.Join("\r\n",g.Item2.Select(r=>r.Item1+": "+r.Item2))));
    }
    public Request(string path){
        byte[] b;
        using(var f=new FileStream(path,FileMode.Open,FileAccess.Read,FileShare.Read)){
            if(f.Length==0)throw new IOException("Файл пуст.");
            if(f.Length>4194304)throw new IOException("Размер файла превышает 4 МБ.");
            b=new BinaryReader(f).ReadBytes((int)f.Length);
        }
        if(b.Length>1 && (b[0]==255 && b[1]==254 || b[0]==254 && b[1]==255))
            Raw=(b[0]==255?Encoding.Unicode:Encoding.BigEndianUnicode).GetString(b,2,b.Length-2);
        else if(!(b.Length>1 && b[0]==48 && b[1]>=128) && !b.Contains((byte)0)){
            try{Raw=new UTF8Encoding(false,true).GetString(b).TrimStart('\uFEFF');}
            catch(DecoderFallbackException){Raw=Encoding.GetEncoding(1251).GetString(b);}
        }
        try{
            Format=Raw==null?"DER → Base64":"Base64";
            byte[] der=b;
            if(Raw!=null){
                string s=Raw.Trim();
                foreach(string header in new[]{"CERTIFICATE REQUEST","NEW CERTIFICATE REQUEST"}){
                    string begin="-----BEGIN "+header+"-----",end="-----END "+header+"-----";
                    if(s.StartsWith(begin,StringComparison.Ordinal)&&s.EndsWith(end,StringComparison.Ordinal)){
                        Format="PEM";s=s.Substring(begin.Length,s.Length-begin.Length-end.Length);break;
                    }
                }
                der=Convert.FromBase64String(s);
            }
            Parse(der);
            if(Raw==null)Raw=Convert.ToBase64String(b,Base64FormattingOptions.InsertLineBreaks)+"\r\n";
            Format="PKCS #10  ·  "+Format;
            return;
        }catch(FormatException){}catch(ArgumentException){}
        Groups.Clear();
        Details.Clear();
        if(Raw==null)throw new IOException("Не удалось распознать двоичный запрос PKCS #10.");
        Format="Текстовый файл  ·  поля PKCS #10 не распознаны";
    }
}
