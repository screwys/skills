#!/bin/sh
# Run once in the guest's Terminal, as admin, from the disc `reims-ctl send` makes of it and our public
# key: ssh with that key, sudo without a password, no sleep, volume 0 at login, no telemetry.
# sudo asks for the password once, and sysadminctl for automatic login.
set -eu

echo "$USER ALL=(ALL) NOPASSWD: ALL" | sudo sh -c 'umask 227; cat > /etc/sudoers.d/nopasswd'
mkdir -p -m 700 ~/.ssh
cat "$(dirname "$0")"/*.pub > ~/.ssh/authorized_keys
chmod 600 ~/.ssh/authorized_keys
sudo launchctl enable system/com.openssh.sshd
sudo launchctl bootstrap system /System/Library/LaunchDaemons/ssh.plist 2>/dev/null || true
sudo sysadminctl -autologin set -userName "$USER" -password -

sudo pmset -a sleep 0 displaysleep 0 disksleep 0
defaults -currentHost write com.apple.screensaver idleTime -int 0

# No boot chime, and the virtio sound device, which comes up at full volume at every boot, at 0
sudo nvram StartupMute=%01
mkdir -p ~/Library/LaunchAgents
cat > ~/Library/LaunchAgents/local.volume0.plist <<'PLIST'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>local.volume0</string>
  <key>ProgramArguments</key><array>
    <string>/usr/bin/osascript</string><string>-e</string>
    <string>set volume output volume 0 without output muted</string>
  </array>
  <key>RunAtLoad</key><true/>
</dict></plist>
PLIST

# Mac and app analytics
history='/Library/Application Support/CrashReporter/DiagnosticMessagesHistory.plist'
for key in AutoSubmit ThirdPartyDataSubmit; do
  sudo defaults write "$history" $key -bool false
done
sudo chmod 644 "$history"
# Personalised ads
defaults write com.apple.AdLib allowApplePersonalizedAdvertising -bool false
# Siri, and what Siri, dictation and searches share (2: declined)
defaults write com.apple.assistant.support 'Assistant Enabled' -bool false
defaults write com.apple.assistant.support 'Siri Data Sharing Opt-In Status' -int 2
defaults write com.apple.assistant.support 'Search Queries Data Sharing Status' -int 2
# Spotlight's Show Related Content, from Apple and its partners; the list holds what is turned off
defaults write com.apple.Spotlight EnabledPreferenceRules -array Custom.relatedContents
