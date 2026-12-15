using System;
using System.IO;
using System.Windows;
using System.Windows.Input;
using System.Windows.Media;
using System.Windows.Media.Imaging;
using System.Windows.Markup;
using System.Windows.Controls;
using System.Windows.Automation;
using System.Windows.Threading;
using System.Reflection;
using Microsoft.Win32;

[assembly: AssemblyTitle("REQ Viewer")]
[assembly: AssemblyProduct("REQ Viewer")]
[assembly: AssemblyCompany("Петровский Дмитрий")]
[assembly: AssemblyVersion("1.0.2.0")]
[assembly: AssemblyFileVersion("1.0.2.0")]

class Viewer {
    public Window W;
    Button[] modes;
    TextBox body;
    TextBlock status;
    StackPanel rows;
    ScrollViewer list;
    Request doc;
    bool expanded;
    int tab;
    DispatcherTimer timer=new DispatcherTimer();
    T Get<T>(string name) where T:class{return W.FindName(name) as T;}
    Button Btn(string name){return Get<Button>(name);}
    static Stream Resource(string name){return Assembly.GetExecutingAssembly().GetManifestResourceStream(name);}
    static Brush ColorOf(string hex){return (Brush)new BrushConverter().ConvertFromString(hex);}
    public Viewer(){
        using(var stream=Resource("Window.xaml"))W=(Window)XamlReader.Load(stream);
        W.Height=Math.Min(W.Height,SystemParameters.WorkArea.Height-35);
        W.Width=Math.Min(W.Width,SystemParameters.WorkArea.Width-25);
        var icon=BitmapFrame.Create(Resource("icon.png"),BitmapCreateOptions.None,BitmapCacheOption.OnLoad);
        W.Icon=icon;Get<Image>("Logo").Source=Get<Image>("BigLogo").Source=icon;
        body=Get<TextBox>("Body");status=Get<TextBlock>("Status");
        rows=Get<StackPanel>("Rows");list=Get<ScrollViewer>("List");
        modes=new[]{Btn("Fields"),Btn("Plain"),Btn("Source")};
        for(int i=0;i<3;i++){int j=i;modes[i].Click+=delegate{Switch(j);};}
        Btn("Open").Click+=Choose;Btn("Choose").Click+=Choose;
        Btn("About").Click+=delegate{AboutDialog().ShowDialog();};
        Btn("CopyAll").Click+=delegate{Copy(All());};
        timer.Interval=TimeSpan.FromSeconds(2.4);timer.Tick+=delegate{Hint();};
        W.PreviewKeyDown+=KeyDown;
        W.PreviewDragOver+=(s,e)=>{e.Effects=e.Data.GetDataPresent(DataFormats.FileDrop)?DragDropEffects.Copy:DragDropEffects.None;e.Handled=true;};
        W.PreviewDrop+=(s,e)=>{
            var paths=e.Data.GetData(DataFormats.FileDrop) as string[];
            if(paths!=null && paths.Length>0)Load(paths[0]);
            e.Handled=true;
        };
    }
    public Window AboutDialog(){
        const string url="https://github.com/Tripswarlock/req-viewer";
        string date;
        using(var rd=new StreamReader(Resource("build-date.txt")))date=rd.ReadToEnd().Trim();
        var dlg=new Window{Title="О программе",Icon=W.Icon,ResizeMode=ResizeMode.NoResize,
            WindowStartupLocation=WindowStartupLocation.CenterOwner,SizeToContent=SizeToContent.WidthAndHeight,
            ShowInTaskbar=false,Background=W.Background,FontFamily=W.FontFamily,FontSize=15,Foreground=W.Foreground};
        if(W.IsVisible)dlg.Owner=W;
        var panel=new StackPanel{Margin=new Thickness(28,24,28,22),MinWidth=332};
        dlg.Content=panel;
        panel.Children.Add(new Image{Source=W.Icon,Width=76,Height=76});
        panel.Children.Add(new TextBlock{Text="REQ Viewer",TextAlignment=TextAlignment.Center,FontSize=23,FontWeight=FontWeights.SemiBold,Margin=new Thickness(0,8,0,3)});
        string version=Assembly.GetExecutingAssembly().GetName().Version.ToString(3);
        panel.Children.Add(new TextBlock{Text="Версия "+version,TextAlignment=TextAlignment.Center,Foreground=ColorOf("#626E80")});
        var detail=new StackPanel();
        panel.Children.Add(new Border{Background=Brushes.White,CornerRadius=new CornerRadius(14),Padding=new Thickness(18,14,18,14),Margin=new Thickness(0,18,0,16),Child=detail});
        foreach(var pair in new[]{new[]{"Автор","Петровский Дмитрий"},new[]{"Дата сборки",date},new[]{"Лицензия","GNU GPL v3"}}){
            var line=new DockPanel{Margin=new Thickness(0,4,0,4)};
            line.Children.Add(new TextBlock{Text=pair[0],Foreground=ColorOf("#626E80")});
            var value=new TextBlock{Text=pair[1],TextAlignment=TextAlignment.Right,FontWeight=FontWeights.SemiBold};
            if(pair[0]=="Лицензия"){
                value.Text="";
                var license=new System.Windows.Documents.Hyperlink(new System.Windows.Documents.Run(pair[1]));
                license.Click+=delegate{
                    string terms;
                    using(var f=new StreamReader(Resource("LICENSE")))terms=f.ReadToEnd();
                    var box=new TextBox{Text=terms,IsReadOnly=true,TextWrapping=TextWrapping.Wrap,FontFamily=new FontFamily("Consolas"),FontSize=14,Padding=new Thickness(16),VerticalScrollBarVisibility=ScrollBarVisibility.Auto};
                    new Window{Title="GNU GPL v3",Content=box,Owner=dlg,Width=720,Height=Math.Min(620,SystemParameters.WorkArea.Height-30),WindowStartupLocation=WindowStartupLocation.CenterOwner}.ShowDialog();
                };
                value.Inlines.Add(license);
            }
            line.Children.Add(value);
            detail.Children.Add(line);
        }
        var link=new System.Windows.Documents.Hyperlink(new System.Windows.Documents.Run("github.com/Tripswarlock/req-viewer")){
            NavigateUri=new Uri(url),ToolTip=url,Foreground=ColorOf("#1069D8")};
        link.RequestNavigate+=(s,e)=>{
            e.Handled=true;
            try{System.Diagnostics.Process.Start(new System.Diagnostics.ProcessStartInfo(url){UseShellExecute=true});}
            catch(System.ComponentModel.Win32Exception){MessageBox.Show(dlg,"Откройте ссылку в браузере\n"+url,"REQ Viewer");}
        };
        var hyperlink=new TextBlock{TextAlignment=TextAlignment.Center};
        hyperlink.Inlines.Add(link);
        panel.Children.Add(hyperlink);
        var state=new TextBlock{Text="Проверка по запросу через GitHub",TextAlignment=TextAlignment.Center,Foreground=ColorOf("#626E80"),FontSize=13,Width=330,TextWrapping=TextWrapping.Wrap,Margin=new Thickness(0,16,0,12)};
        panel.Children.Add(state);
        var actions=new StackPanel{Orientation=Orientation.Horizontal,HorizontalAlignment=HorizontalAlignment.Center};
        var check=new Button{Content="Проверить обновления",Style=Btn("Open").Style,Background=ColorOf("#106FE4"),Foreground=Brushes.White};
        Updates.Bind(dlg,check,state,new Version(version));
        actions.Children.Add(check);
        var close=new Button{Content="Закрыть",IsCancel=true,Style=Btn("Open").Style,Margin=new Thickness(8,0,0,0)};
        close.Click+=delegate{dlg.Close();};
        actions.Children.Add(close);
        panel.Children.Add(actions);
        return dlg;
    }
    void KeyDown(object sender,KeyEventArgs e){
        if(Keyboard.Modifiers==ModifierKeys.Control && e.Key==Key.O){Choose(null,null);e.Handled=true;}
        if(doc==null)return;
        if(Keyboard.Modifiers==(ModifierKeys.Control|ModifierKeys.Shift) && e.Key==Key.C){Copy(All());e.Handled=true;}
        if(Keyboard.Modifiers==ModifierKeys.Control && e.Key==Key.A){
            if(tab==0)Switch(1);
            body.Focus();body.SelectAll();e.Handled=true;
        }
        if(Keyboard.Modifiers==ModifierKeys.Control && e.Key==Key.C){
            var field=Keyboard.FocusedElement as TextBox;
            if(field!=null && field.SelectionLength>0){Copy(field.SelectedText);e.Handled=true;}
        }
    }
    string All(){
        if(tab==2)return doc.Raw;
        if(tab==1)return doc.Text+"\r\n\r\n"+doc.DetailText+"\r\n\r\nИсходник\r\n"+doc.Raw;
        return doc.Text+(expanded?"\r\n\r\n"+doc.DetailText:"");
    }
    void Hint(){
        timer.Stop();status.Foreground=ColorOf("#626E80");
        status.Text=tab==0?"Нажмите значок справа, чтобы скопировать значение.   Ctrl+C — выделенный фрагмент.":"Ctrl+A — выделить всё.   Ctrl+C — скопировать выделенное.";
    }
    void Copy(string s){
        try{
            Clipboard.SetDataObject(s,true);
            status.Text="Скопировано в буфер обмена";status.Foreground=ColorOf("#137451");
        }catch(Exception){status.Text="Не удалось скопировать. Повторите попытку.";status.Foreground=ColorOf("#BE3232");}
        timer.Stop();timer.Start();
    }
    void Choose(object sender,RoutedEventArgs args){
        var dialog=new OpenFileDialog{Title="Открыть запрос",Filter="Запросы (*.req, *.csr, *.p10)|*.req;*.csr;*.p10|Все файлы|*.*"};
        if(dialog.ShowDialog(W)==true)Load(dialog.FileName);
    }
    public void Load(string path){
        Request d;
        try{d=new Request(path);}
        catch(Exception ex){MessageBox.Show(W,"Не удалось открыть файл.\n"+ex.Message,"REQ Viewer",MessageBoxButton.OK,MessageBoxImage.Warning);return;}
        doc=d;
        string name=Path.GetFileName(path);
        W.Title=name+" — REQ Viewer";
        Get<TextBlock>("Filename").Text=name;
        Get<TextBlock>("Filename").ToolTip=path;
        Get<TextBlock>("Format").Text=doc.Format;
        Get<Border>("Empty").Visibility=Visibility.Collapsed;
        Get<DockPanel>("Toolbar").Visibility=Visibility.Visible;
        rows.Children.Clear();body.Clear();
        expanded=false;
        if(doc.Details.Count>0){
            var toggle=new Button{Content="▸   Технические данные",HorizontalAlignment=HorizontalAlignment.Left,
                Padding=new Thickness(13,8,14,8),ToolTip="Subject, идентификаторы OID, параметры и открытый ключ"};
            AutomationProperties.SetName(toggle,"Технические данные");
            rows.Children.Add(toggle);
            var card=new StackPanel();
            var section=new Border{Background=Brushes.White,CornerRadius=new CornerRadius(15),Child=card,
                Padding=new Thickness(17,4,10,4),Margin=new Thickness(0,9,0,0),Visibility=Visibility.Collapsed};
            rows.Children.Add(section);
            toggle.Click+=delegate{
                if(card.Children.Count==0)
                    foreach(var pair in doc.Details)Row(card,pair.Item1,pair.Item2,true);
                expanded=!expanded;
                toggle.Content=expanded?"▾   Технические данные":"▸   Технические данные";
                section.Visibility=expanded?Visibility.Visible:Visibility.Collapsed;
            };
        }
        foreach(var group in doc.Groups){
            rows.Children.Add(new TextBlock{Text=group.Item1,FontWeight=FontWeights.SemiBold,Foreground=ColorOf("#546175"),Margin=new Thickness(5,rows.Children.Count==0?0:19,0,9)});
            var card=new StackPanel();
            rows.Children.Add(new Border{Background=Brushes.White,CornerRadius=new CornerRadius(15),Child=card,Padding=new Thickness(17,4,10,4)});
            foreach(var pair in group.Item2)Row(card,pair.Item1,pair.Item2);
        }
        modes[0].IsEnabled=modes[1].IsEnabled=doc.Groups.Count>0;
        Switch(doc.Groups.Count>0?0:2);list.ScrollToTop();
    }
    void Row(StackPanel card,string key,string val,bool compact=false){
        var grid=new Grid{Margin=new Thickness(0,compact?1:5,0,compact?1:5),MinHeight=compact?29:34};
        grid.ColumnDefinitions.Add(new ColumnDefinition{Width=new GridLength(compact?187:238)});
        grid.ColumnDefinitions.Add(new ColumnDefinition());
        grid.ColumnDefinitions.Add(new ColumnDefinition{Width=new GridLength(38)});
        var label=new TextBlock{Text=key,TextWrapping=TextWrapping.Wrap,Margin=new Thickness(0,3,14,3),VerticalAlignment=VerticalAlignment.Center,Foreground=ColorOf("#5A6679")};
        var value=new TextBox{Text=val,FontSize=15,VerticalAlignment=VerticalAlignment.Center};
        if(key.EndsWith("(HEX)"))value.FontFamily=new FontFamily("Consolas");
        AutomationProperties.SetName(value,key);
        var glyph=new Grid{Width=17,Height=19};
        for(int i=0;i<2;i++)glyph.Children.Add(new Border{Width=12,Height=14,CornerRadius=new CornerRadius(3),BorderBrush=ColorOf("#1775E6"),BorderThickness=new Thickness(1.5),Background=Brushes.White,HorizontalAlignment=i==0?HorizontalAlignment.Left:HorizontalAlignment.Right,VerticalAlignment=i==0?VerticalAlignment.Top:VerticalAlignment.Bottom});
        var copy=new Button{Content=glyph,Padding=new Thickness(7),ToolTip="Копировать значение · "+key,Background=Brushes.Transparent,VerticalAlignment=VerticalAlignment.Center};
        if(compact)copy.Padding=new Thickness(5);
        AutomationProperties.SetName(copy,"Копировать "+key);
        copy.Click+=delegate{Copy(val);};
        Grid.SetColumn(value,1);Grid.SetColumn(copy,2);
        grid.Children.Add(label);grid.Children.Add(value);grid.Children.Add(copy);
        if(card.Children.Count>0)card.Children.Add(new Border{Height=1,Margin=new Thickness(0,0,8,0),Background=ColorOf("#EAECEF")});
        card.Children.Add(grid);
    }
    public void Switch(int index){
        tab=index;
        for(int i=0;i<3;i++){
            modes[i].Background=i==index?Brushes.White:Brushes.Transparent;
            modes[i].Foreground=ColorOf(i==index?"#1D2431":"#566377");
        }
        list.Visibility=tab==0?Visibility.Visible:Visibility.Collapsed;
        Get<Border>("Sheet").Visibility=tab==0?Visibility.Collapsed:Visibility.Visible;
        if(tab!=0){
            body.FontFamily=new FontFamily(tab==1?"Segoe UI":"Consolas");
            body.Text=All();body.ScrollToHome();
        }
        Hint();
    }
    [STAThread] public static void Main(string[] args){
        var app=new Application();
        var v=new Viewer();
        if(args.Length>0)v.W.Loaded+=delegate{v.Load(args[0]);};
        app.Run(v.W);
    }
}
