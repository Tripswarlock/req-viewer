// SPDX-License-Identifier: GPL-3.0-only
using System;
using System.IO;
using System.Net;
using System.Diagnostics;
using System.Security.Cryptography;
using System.Runtime.Serialization;
using System.Runtime.Serialization.Json;
using System.Text.RegularExpressions;
using System.Threading.Tasks;
using System.Windows;
using System.Windows.Controls;

static class Updates {
    const string Repo="Tripswarlock/req-viewer";
    const string Releases="https://github.com/"+Repo+"/releases/download/";
    const string Latest="https://api.github.com/repos/"+Repo+"/releases/latest";

    [DataContract] class Release {
        [DataMember(IsRequired=true)] public string tag_name {get;set;}
        [DataMember(IsRequired=true)] public bool prerelease {get;set;}
        [DataMember(IsRequired=true)] public bool draft {get;set;}
        [DataMember(IsRequired=true)] public Asset[] assets {get;set;}
    }
    [DataContract] public class Asset {
        [DataMember] public string name {get;set;}
        [DataMember] public string digest {get;set;}
        [DataMember] public long size {get;set;}
        [DataMember] public string browser_download_url {get;set;}
        public string Version;
    }
    static byte[] Get(string url,int limit){
        ServicePointManager.SecurityProtocol|=SecurityProtocolType.Tls12;
        var req=(HttpWebRequest)WebRequest.Create(url);
        req.UserAgent="REQ-Viewer";
        req.Timeout=req.ReadWriteTimeout=20000;
        req.MaximumAutomaticRedirections=4;
        using(var response=(HttpWebResponse)req.GetResponse())
        using(var input=response.GetResponseStream())
        using(var output=new MemoryStream()){
            if(response.ResponseUri.Scheme!="https" || response.ContentLength>limit)throw new InvalidDataException();
            byte[] buf=new byte[32768];
            int n;
            while((n=input.Read(buf,0,buf.Length))>0){
                if(output.Length+n>limit)throw new InvalidDataException();
                output.Write(buf,0,n);
            }
            return output.ToArray();
        }
    }
    public static Asset Parse(byte[] data,Version current){
        Release rel;
        using(var s=new MemoryStream(data))
            rel=(Release)new DataContractJsonSerializer(typeof(Release)).ReadObject(s);
        if(rel.draft || rel.prerelease || !Regex.IsMatch(rel.tag_name,@"\Av[0-9]{1,5}\.[0-9]{1,5}\.[0-9]{1,5}\z"))throw new InvalidDataException();
        string v=rel.tag_name.Substring(1);
        if(new Version(v)<=current)return null;
        string file="REQ-Viewer-"+v+".msi";
        foreach(var a in rel.assets){
            if(a.name!=file || a.browser_download_url!=Releases+rel.tag_name+"/"+file)continue;
            if(a.size<=0 || a.size>33554432 || !Regex.IsMatch(a.digest??"",@"\Asha256:[a-f0-9]{64}\z"))throw new InvalidDataException();
            a.Version=v;
            return a;
        }
        throw new InvalidDataException();
    }
    public static Asset Check(Version current){return Parse(Get(Latest,1048576),current);}
    public static void Verify(byte[] data,Asset a){
        using(var sha=SHA256.Create()){
            string hash=BitConverter.ToString(sha.ComputeHash(data)).Replace("-","").ToLowerInvariant();
            if(data.LongLength!=a.size || "sha256:"+hash!=a.digest)throw new InvalidDataException();
        }
    }
    public static string Download(Asset a){
        var bytes=Get(a.browser_download_url,(int)a.size);
        Verify(bytes,a);
        var directory=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"ReqViewer","Updates",Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(directory);
        string file=Path.Combine(directory,a.name);
        using(var stream=new FileStream(file,FileMode.CreateNew,FileAccess.Write))stream.Write(bytes,0,bytes.Length);
        return file;
    }
    public static void Bind(Window dlg,Button button,TextBlock status,Version current){
        Asset next=null;
        button.Click+=async delegate{
            button.IsEnabled=false;
            bool downloading=next!=null;
            status.Text=downloading?"Загрузка и проверка пакета…":"Проверка релизов GitHub…";
            try{
                if(!downloading){
                    next=await Task.Run(()=>Check(current));
                    if(next==null)status.Text="Установлена актуальная версия.";
                    else{
                        status.Text="Доступна новая версия. При обновлении окно закроется.";
                        button.Content="Обновить до "+next.Version;
                    }
                }else{
                    string path=await Task.Run(()=>Download(next));
                    if(!dlg.IsVisible)return;
                    Process.Start(new ProcessStartInfo(Path.Combine(Environment.SystemDirectory,"msiexec.exe"),"/i \""+path+"\""){UseShellExecute=false});
                    Application.Current.Shutdown();
                }
            }catch(Exception){
                status.Text=downloading?"Не удалось проверить или запустить пакет. Повторите попытку.":"Не удалось проверить обновления. Повторите попытку позже.";
                next=null;
                button.Content="Проверить обновления";
            }finally{button.IsEnabled=true;}
        };
    }
}
