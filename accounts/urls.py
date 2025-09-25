from django.urls import path
from django.contrib.auth import views as auth_views
from accounts.views import (
    login_page, register_page, user_logout, activate_email_account,
    profile_view, change_password, update_shipping_address,
    cart, add_to_cart, update_cart_item, remove_cart, remove_coupon,
    success, order_history, order_details, download_invoice, delete_account
)
from accounts.views import easypaisa_callback, jazzcash_callback

urlpatterns = [
    # Authentication URLs
    path('login/', login_page, name="login"),
    path('register/', register_page, name="register"),
    path('logout/', user_logout, name='logout'),
    path('activate/<str:email_token>/', activate_email_account, name='activate_email_account' ), 
    
    # Use str converter explicitly

    # Profile Management
    path('profile/<str:username>/', profile_view, name='profile'), # Consider using slug converter for usernames
    path('change-password/', change_password, name='change_password'),
    path('shipping-address/', update_shipping_address, name='shipping-address'),
    
    # Password Reset (Django Built-in)
    path('password_reset/', auth_views.PasswordResetView.as_view(
        template_name='registration/password_reset_form.html',
        email_template_name='registration/password_reset_email.txt',  # Use .txt for plaintext
        html_email_template_name='registration/password_reset_email.html'  # HTML version
    ), name='password_reset'),
    path('password_reset/done/', auth_views.PasswordResetDoneView.as_view(
        template_name='registration/password_reset_done.html'
    ), name='password_reset_done'),
    path('reset/<uidb64>/<token>/', auth_views.PasswordResetConfirmView.as_view(
        template_name='registration/password_reset_confirm.html'
    ), name='password_reset_confirm'),
    path('reset/done/', auth_views.PasswordResetCompleteView.as_view(
        template_name='registration/password_reset_complete.html'
    ), name='password_reset_complete'),

    # Cart Functionality
    path('cart/', cart, name="cart"),
    path('add-to-cart/<uuid:uid>/', add_to_cart, name="add_to_cart"),  # Use UUID converter if product IDs are UUIDs
    path('update_cart_item/', update_cart_item, name='update_cart_item'),
    path('remove-cart/<uuid:uid>/', remove_cart, name="remove_cart"),  # Use UUID converter
    path('remove-coupon/<int:cart_id>/', remove_coupon, name="remove_coupon"),  # Use int converter

    # Order Management
    path('success/', success, name="success"),
    path('order-history/', order_history, name='order_history'),
    path('order-details/<uuid:order_id>/', order_details, name='order_details'),  # Use UUID if order IDs are UUIDs
    path('order-details/<uuid:order_id>/download/', download_invoice, name='download_invoice'),

    # Account Deletion
    path('delete-account/', delete_account, name='delete_account'),
    path('easypaisa-callback/', easypaisa_callback, name='easypaisa_callback'),
    path('jazzcash-callback/', jazzcash_callback, name='jazzcash_callback'),
]