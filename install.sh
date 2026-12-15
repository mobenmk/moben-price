#!/data/data/com.termux/files/usr/bin/bash
# نصب مقایسه قیمت - فقط یک بار اجرا کن
REPO="https://github.com/mobenmk/moben-price.git"
pkg install -y python git termux-api || { echo "نصب بسته‌ها خطا داد؛ دوباره بزن"; exit 1; }
pip install requests beautifulsoup4 || { echo "نصب پایتون‌پکیج‌ها خطا داد؛ دوباره بزن"; exit 1; }
rm -rf "$HOME/moben-price"
git clone "$REPO" "$HOME/moben-price" || { echo "دانلود برنامه خطا داد"; exit 1; }
cat > "$PREFIX/bin/price" <<'EOF'
#!/data/data/com.termux/files/usr/bin/bash
exec python "$HOME/moben-price/app.py" "$@"
EOF
chmod +x "$PREFIX/bin/price"
echo "✅ تموم شد! حالا فقط بنویس:  price"
