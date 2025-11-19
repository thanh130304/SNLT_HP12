document.addEventListener('DOMContentLoaded', function() {

    // --- Toast thông báo ---
    function showToast(message, type='success') {
        const toast = document.createElement('div');
        toast.className = `alert alert-${type} position-fixed top-0 end-0 m-3`;
        toast.style.zIndex = 9999;
        toast.innerText = message;
        document.body.appendChild(toast);
        setTimeout(() => {
            toast.style.transition = 'opacity 0.5s';
            toast.style.opacity = '0';
            setTimeout(() => toast.remove(), 500);
        }, 3000);
    }

    // --- Buy page: Thêm vào giỏ hàng ---
    document.querySelectorAll('.add-cart-btn').forEach(btn => {
        btn.addEventListener('click', async function() {
            const row = btn.closest('tr');
            const product_id = row.dataset.productId;
            const qtyInput = row.querySelector('.qty-input');
            const qty = parseInt(qtyInput.value);
            const stock = parseInt(row.querySelector('.quantity-available').innerText);

            if(qty < 1){
                alert('Số lượng phải lớn hơn 0');
                return;
            }
            if(qty > stock){
                alert('Bạn đang mua quá số lượng của cửa hàng');
                return;
            }

            try {
                const resp = await fetch(`/add_to_cart/${product_id}`, {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ quantity: qty })
                });
                const data = await resp.json();
                if(resp.ok && data.success){
                    showToast('Đã thêm vào giỏ hàng', 'success');
                } else {
                    showToast(data.error || 'Thêm thất bại', 'danger');
                }
            } catch(err){
                showToast('Có lỗi xảy ra', 'danger');
            }
        });
    });

    // --- Cart page ---
    const cartTable = document.getElementById('cart-table');
    const totalCell = document.getElementById('total');

    function updateTotal(){
        let total = 0;
        cartTable.querySelectorAll('tbody tr[data-cart-id]').forEach(row=>{
            const price = parseFloat(row.querySelector('.price').innerText);
            const qty = parseInt(row.querySelector('.quantity').innerText);
            row.querySelector('.subtotal').innerText = (price*qty).toFixed(2);
            total += price*qty;
        });
        totalCell.innerText = total.toFixed(2);
    }
    updateTotal();

    // Xóa sản phẩm khỏi cart
    cartTable.querySelectorAll('.remove-btn').forEach(btn=>{
        btn.addEventListener('click', async ()=>{
            const row = btn.closest('tr');
            const cart_id = row.dataset.cartId;
            if(!confirm('Bạn có chắc muốn xóa khỏi giỏ hàng?')) return;
            try{
                const resp = await fetch(`/remove_cart/${cart_id}`);
                if(resp.ok){
                    row.remove();
                    updateTotal();
                    showToast('Đã xóa khỏi giỏ hàng', 'success');
                }else{
                    showToast('Xóa thất bại', 'danger');
                }
            }catch(err){
                showToast('Có lỗi xảy ra', 'danger');
            }
        });
    });

    // Thanh toán
    const checkoutForm = document.getElementById('cart-form');
    checkoutForm.addEventListener('submit', async function(e){
        e.preventDefault();
        if(!confirm('Xác nhận thanh toán?')) return;
        try{
            const resp = await fetch(checkoutForm.getAttribute('action'), {method:'POST'});
            if(resp.ok){
                cartTable.querySelectorAll('tbody tr[data-cart-id]').forEach(r=>r.remove());
                totalCell.innerText='0';
                showToast('Thanh toán thành công', 'success');
            } else {
                showToast('Thanh toán thất bại', 'danger');
            }
        }catch(err){
            showToast('Có lỗi xảy ra', 'danger');
        }
    });
});
