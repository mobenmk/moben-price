#!/data/data/com.termux/files/usr/bin/bash
# نصب مقایسه قیمت. کلمه‌ی اجرا رو می‌تونی عوض کنی:
CMD="ghimat"
REPO="https://github.com/mobenmk/moben-price.git"
D="$HOME/moben-price"
pkg install -y python git termux-api || { echo "نصب بسته‌ها خطا داد؛ دوباره بزن"; exit 1; }
pip install requests || { echo "نصب پایتون‌پکیج خطا داد؛ دوباره بزن"; exit 1; }
if [ -d "$D/.git" ]; then git -C "$D" pull; else git clone "$REPO" "$D" || { echo "دانلود برنامه خطا داد"; exit 1; }; fi
cat > "$PREFIX/bin/$CMD" <<EOT
#!/data/data/com.termux/files/usr/bin/bash
exec python "$D/app.py" "\$@"
EOT
chmod +x "$PREFIX/bin/$CMD"
echo "✅ تموم شد! حالا فقط بنویس:  $CMD"
