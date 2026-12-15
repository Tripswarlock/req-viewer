param([switch]$TestBuild)
$ErrorActionPreference='Stop'
Set-Location $PSScriptRoot
[IO.File]::WriteAllText("$PSScriptRoot\build-date.txt", [DateTime]::Now.ToString('dd.MM.yyyy',[Globalization.CultureInfo]::InvariantCulture))
$framework = "$env:WINDIR\Microsoft.NET\Framework\v4.0.30319"
$refs = @("WindowsBase","PresentationCore","PresentationFramework","UIAutomationTypes") | ForEach-Object { "/r:$framework\WPF\$_.dll" }
$refs += "/r:$framework\System.Xaml.dll","/nologo","/optimize+","/codepage:65001","/resource:Window.xaml","/resource:labels.tsv","/resource:icon.png","/win32icon:icon.ico"
$refs += "/resource:build-date.txt","/resource:LICENSE","/r:System.Runtime.Serialization.dll"
& "$framework\csc.exe" @refs /target:winexe /out:ReqViewer.exe Viewer.cs Reader.cs Updates.cs
if($LASTEXITCODE){throw 'Compilation failed'}
if($TestBuild){
    & "$framework\csc.exe" @refs /target:exe /main:Test /out:..\Test.exe Viewer.cs Reader.cs Updates.cs ..\Test.cs
    if($LASTEXITCODE){throw 'Test compilation failed'}
}
