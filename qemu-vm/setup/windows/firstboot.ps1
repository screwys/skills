# First logon of the Windows test VM: SSH with one key, no sleep or lock, permanent autologon, volume 0, no telemetry or ads.
$ErrorActionPreference = 'Continue'

# OpenSSH server, key login only, PowerShell as the shell
Add-WindowsCapability -Online -Name OpenSSH.Server~~~~0.0.1.0
Set-Service sshd -StartupType Automatic
Start-Service sshd
Set-Content -Path C:\ProgramData\ssh\administrators_authorized_keys -Value '{{SSH_PUBLIC_KEY}}' -Encoding ascii
icacls.exe C:\ProgramData\ssh\administrators_authorized_keys /inheritance:r /grant 'Administrators:F' /grant 'SYSTEM:F'
$config = 'C:\ProgramData\ssh\sshd_config'
(Get-Content $config) -replace '^#?PasswordAuthentication .*', 'PasswordAuthentication no' | Set-Content $config -Encoding ascii
New-ItemProperty -Path HKLM:\SOFTWARE\OpenSSH -Name DefaultShell -PropertyType String -Force -Value "$env:WINDIR\System32\WindowsPowerShell\v1.0\powershell.exe"
# QEMU's user network is unidentified, so Windows treats it as Public; the capability's rule is Private only.
if (Get-NetFirewallRule -Name OpenSSH-Server-In-TCP -ErrorAction SilentlyContinue) {
    Set-NetFirewallRule -Name OpenSSH-Server-In-TCP -Profile Any
} else {
    New-NetFirewallRule -Name OpenSSH-Server-In-TCP -DisplayName 'OpenSSH Server' -Direction Inbound -Protocol TCP -LocalPort 22 -Action Allow -Profile Any
}
Restart-Service sshd

# Permanent autologon for admin (blank password), no lock screen, no sleep
$winlogon = 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion\Winlogon'
Set-ItemProperty $winlogon AutoAdminLogon '1'
Set-ItemProperty $winlogon DefaultUserName 'admin'
Set-ItemProperty $winlogon DefaultPassword ''
Remove-ItemProperty $winlogon AutoLogonCount -ErrorAction SilentlyContinue
if (-not (Test-Path HKLM:\SOFTWARE\Policies\Microsoft\Windows\Personalization)) { New-Item -Path HKLM:\SOFTWARE\Policies\Microsoft\Windows\Personalization -Force | Out-Null }
Set-ItemProperty HKLM:\SOFTWARE\Policies\Microsoft\Windows\Personalization NoLockScreen 1 -Type DWord
powercfg.exe /change monitor-timeout-ac 0
powercfg.exe /change standby-timeout-ac 0
powercfg.exe /hibernate off
Set-ItemProperty 'HKCU:\Control Panel\Desktop' ScreenSaveActive '0'

# Admins elevate without a consent prompt; UAC itself stays on
Set-ItemProperty HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Policies\System ConsentPromptBehaviorAdmin 0 -Type DWord

# Windows Update never restarts the VM by itself
if (-not (Test-Path HKLM:\SOFTWARE\Policies\Microsoft\Windows\WindowsUpdate\AU)) { New-Item -Path HKLM:\SOFTWARE\Policies\Microsoft\Windows\WindowsUpdate\AU -Force | Out-Null }
Set-ItemProperty HKLM:\SOFTWARE\Policies\Microsoft\Windows\WindowsUpdate\AU NoAutoRebootWithLoggedOnUsers 1 -Type DWord

# Output volume to 0 once, unmuted, so a sound check only needs the volume raised
Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
[Guid("5CDF2C82-841E-4546-9722-0CF74078229A"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface IAudioEndpointVolume {
  int f1(); int f2(); int f3(); int f4();
  int SetMasterVolumeLevelScalar(float level, Guid context);
  int f6(); int f7(); int f8(); int f9(); int f10(); int f11();
  int SetMute([MarshalAs(UnmanagedType.Bool)] bool mute, Guid context);
}
[Guid("D666063F-1587-4E43-81F1-B948E807363F"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface IMMDevice { int Activate(ref Guid id, int ctx, IntPtr p, [MarshalAs(UnmanagedType.IUnknown)] out object o); }
[Guid("A95664D2-9614-4F35-A746-DE8DB63617E6"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface IMMDeviceEnumerator { int f1(); int GetDefaultAudioEndpoint(int flow, int role, out IMMDevice d); }
[ComImport, Guid("BCDE0395-E52F-467C-8E3D-C4579291692E")] class MMDeviceEnumerator {}
public static class Audio {
  public static void Silence() {
    var e = (IMMDeviceEnumerator)new MMDeviceEnumerator();
    IMMDevice d; e.GetDefaultAudioEndpoint(0, 1, out d);
    var g = typeof(IAudioEndpointVolume).GUID; object o; d.Activate(ref g, 23, IntPtr.Zero, out o);
    var v = (IAudioEndpointVolume)o;
    v.SetMute(false, Guid.Empty);
    v.SetMasterVolumeLevelScalar(0f, Guid.Empty);
  }
}
'@
[Audio]::Silence()

# Telemetry, ads, suggestions, Bing, Copilot, Recall and promo apps off
function Set-Policy($path, $name, $value) {
    # New-Item -Force on an existing key replaces it and drops its values
    if (-not (Test-Path $path)) { New-Item -Path $path -Force | Out-Null }
    Set-ItemProperty -Path $path -Name $name -Value $value -Type DWord
}
$policies = 'HKLM:\SOFTWARE\Policies\Microsoft\Windows'
Set-Policy "$policies\DataCollection" AllowTelemetry 0
Set-Policy "$policies\DataCollection" DoNotShowFeedbackNotifications 1
Set-Policy "$policies\DataCollection" DisableOneSettingsDownloads 1
Set-Policy "$policies\CloudContent" DisableWindowsConsumerFeatures 1
Set-Policy "$policies\CloudContent" DisableConsumerAccountStateContent 1
Set-Policy "$policies\CloudContent" DisableTailoredExperiencesWithDiagnosticData 1
Set-Policy "$policies\CloudContent" DisableWindowsSpotlightFeatures 1
Set-Policy "$policies\AdvertisingInfo" DisabledByGroupPolicy 1
Set-Policy "$policies\System" PublishUserActivities 0
Set-Policy "$policies\System" UploadUserActivities 0
Set-Policy "$policies\Windows Search" AllowCortana 0
Set-Policy "$policies\Windows Search" DisableWebSearch 1
Set-Policy "$policies\Windows Search" ConnectedSearchUseWeb 0
Set-Policy "$policies\WindowsCopilot" TurnOffWindowsCopilot 1
Set-Policy "$policies\WindowsAI" DisableAIDataAnalysis 1
Set-Policy "$policies\WindowsAI" AllowRecallEnablement 0
Set-Policy 'HKLM:\SOFTWARE\Policies\Microsoft\Dsh' AllowNewsAndInterests 0
Set-Policy 'HKLM:\SOFTWARE\Policies\Microsoft\InputPersonalization' AllowInputPersonalization 0
Set-Policy 'HKCU:\Software\Policies\Microsoft\Windows\Explorer' DisableSearchBoxSuggestions 1
Set-Policy 'HKCU:\Software\Policies\Microsoft\Windows\WindowsCopilot' TurnOffWindowsCopilot 1
Set-Policy 'HKCU:\Software\Microsoft\Siuf\Rules' NumberOfSIUFInPeriod 0
Set-Policy 'HKCU:\Software\Microsoft\Windows\CurrentVersion\AdvertisingInfo' Enabled 0
Set-Policy 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Privacy' TailoredExperiencesWithDiagnosticDataEnabled 0
$cdm = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\ContentDeliveryManager'
foreach ($name in 'ContentDeliveryAllowed', 'FeatureManagementEnabled', 'OemPreInstalledAppsEnabled',
        'PreInstalledAppsEnabled', 'PreInstalledAppsEverEnabled', 'SilentInstalledAppsEnabled',
        'SoftLandingEnabled', 'SubscribedContentEnabled', 'SystemPaneSuggestionsEnabled',
        'RotatingLockScreenEnabled', 'RotatingLockScreenOverlayEnabled', 'SubscribedContent-310093Enabled',
        'SubscribedContent-338388Enabled', 'SubscribedContent-338389Enabled', 'SubscribedContent-338393Enabled',
        'SubscribedContent-353694Enabled', 'SubscribedContent-353696Enabled') {
    Set-Policy $cdm $name 0
}
Set-Policy 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Explorer\Advanced' Start_IrisRecommendations 0
Set-Policy 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Explorer\Advanced' ShowSyncProviderNotifications 0
# PowerShell 7 and the .NET SDK send their own telemetry unless these are set
[Environment]::SetEnvironmentVariable('POWERSHELL_TELEMETRY_OPTOUT', '1', 'Machine')
[Environment]::SetEnvironmentVariable('DOTNET_CLI_TELEMETRY_OPTOUT', '1', 'Machine')
foreach ($service in 'DiagTrack', 'dmwappushservice') {
    Stop-Service $service -Force -ErrorAction SilentlyContinue
    Set-Service $service -StartupType Disabled -ErrorAction SilentlyContinue
}
foreach ($task in '\Microsoft\Windows\Application Experience\Microsoft Compatibility Appraiser',
        '\Microsoft\Windows\Application Experience\ProgramDataUpdater',
        '\Microsoft\Windows\Customer Experience Improvement Program\Consolidator',
        '\Microsoft\Windows\Customer Experience Improvement Program\UsbCeip',
        '\Microsoft\Windows\Feedback\Siuf\DmClient',
        '\Microsoft\Windows\Feedback\Siuf\DmClientOnScenarioDownload') {
    $folder, $leaf = $task.Substring(0, $task.LastIndexOf('\') + 1), $task.Substring($task.LastIndexOf('\') + 1)
    Disable-ScheduledTask -TaskPath $folder -TaskName $leaf -ErrorAction SilentlyContinue | Out-Null
}
$promo = 'Microsoft.OutlookForWindows', 'Microsoft.GamingApp', 'Microsoft.XboxGamingOverlay',
    'Microsoft.XboxIdentityProvider', 'Microsoft.XboxSpeechToTextOverlay', 'Microsoft.Xbox.TCUI',
    'Microsoft.MicrosoftSolitaireCollection', 'Microsoft.BingNews', 'Microsoft.BingWeather',
    'Microsoft.BingSearch', 'Microsoft.GetHelp', 'Microsoft.Getstarted', 'Microsoft.Copilot',
    'Microsoft.Windows.Ai.Copilot.Provider', 'Microsoft.MicrosoftOfficeHub', 'Clipchamp.Clipchamp',
    'MSTeams', 'MicrosoftCorporationII.MicrosoftFamily', 'Microsoft.YourPhone', 'Microsoft.People',
    'Microsoft.WindowsFeedbackHub', 'Microsoft.549981C3F5F10', '*LinkedIn*', '*WhatsApp*',
    '*AdobeExpress*', '*Instagram*', '*Facebook*', '*Spotify*', '*TikTok*', '*Disney*'
foreach ($name in $promo) {
    Get-AppxPackage -AllUsers -Name $name | Remove-AppxPackage -AllUsers -ErrorAction SilentlyContinue
    Get-AppxProvisionedPackage -Online | Where-Object DisplayName -Like $name |
        Remove-AppxProvisionedPackage -Online -ErrorAction SilentlyContinue | Out-Null
}

Set-Content C:\firstboot.done (Get-Date -Format o)
