import os
import json
import uuid
import razorpay

from weasyprint import CSS, HTML
from products.models import *
from django.urls import reverse
from django.conf import settings
from django.contrib import messages
from django.http import JsonResponse
from home.models import ShippingAddress
from django.contrib.auth.models import User
from django.template.loader import get_template
from accounts.models import Profile, Cart, CartItem, Order, OrderItem
from base.emails import send_account_activation_email
from django.views.decorators.http import require_POST
from django.contrib.auth import update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.http import HttpResponseRedirect, HttpResponse
from django.contrib.auth import authenticate, login, logout
from django.utils.http import url_has_allowed_host_and_scheme
from django.shortcuts import redirect, render, get_object_or_404
from accounts.forms import UserUpdateForm, UserProfileForm, ShippingAddressForm, CustomPasswordChangeForm
from django.db import IntegrityError
from django.core.exceptions import MultipleObjectsReturned
from django.db import IntegrityError
from django.core.exceptions import MultipleObjectsReturned
from django.views.decorators.csrf import csrf_exempt
# Create your views here.
# At the top of views.py
from django.core.mail import send_mail
from django.conf import settings
from django.core.mail import send_mail
from django.conf import settings
from django.urls import reverse
import uuid
from django.template.loader import render_to_string
from django.utils.html import strip_tags
def login_page(request):
    if request.method == 'POST':
        username = request.POST.get('username')
        password = request.POST.get('password')

        # Check user exists
        if not User.objects.filter(username=username).exists():
            messages.error(request, 'Invalid username')
            return redirect('login')

        user = authenticate(username=username, password=password)

        if not user:
            messages.error(request, 'Invalid credentials')
            return redirect('login')

        # Log user details for debugging
        print(f"Authenticated user: {user}, Active: {user.is_active}")

        # Check email verification
        try:
            profile = user.profile
            if not profile.is_email_verified:
                messages.error(request, 'Account not verified. Check your email!')
                return redirect('login')
        except Profile.DoesNotExist:
            messages.error(request, 'Profile missing. Contact support')
            return redirect('login')

        login(request, user)
        messages.success(request, 'Login successful')
        return redirect('index')

    return render(request, 'accounts/login.html')

def register_page(request):
    if request.method == 'POST':
        username = request.POST.get('username').strip()
        first_name = request.POST.get('first_name').strip()
        last_name = request.POST.get('last_name').strip()
        email = request.POST.get('email').strip()
        password = request.POST.get('password').strip()

        # Validation checks
        if User.objects.filter(username=username).exists():
            messages.error(request, 'Username already exists!')
            return redirect('register')

        if User.objects.filter(email=email).exists():
            messages.error(request, 'Email already registered!')
            return redirect('register')

        try:
            # Create user (inactive by default)
            user = User.objects.create_user(
                username=username,
                first_name=first_name,
                last_name=last_name,
                email=email,
                password=password,
                is_active=False
            )

            # Create profile with email token
            profile, created = Profile.objects.get_or_create(user=user)
            profile.email_token = str(uuid.uuid4())
            profile.save()

            # Build activation link
            activation_path = reverse('activate_email_account',  kwargs={'email_token': profile.email_token})
            activation_link = request.build_absolute_uri(activation_path)

            # Email content
            subject = 'Activate Your Account'
            html_message = render_to_string('accounts/activation_email.html', {
                'activation_link': activation_link,
                'user': user
            })
            plain_message = strip_tags(html_message)

            # Send email
            send_mail(
                subject,
                plain_message,
                settings.DEFAULT_FROM_EMAIL,
                [email],
                html_message=html_message,
                fail_silently=False,
            )

            messages.success(request, 'Activation email sent! Check your inbox.')
            return redirect('login')

        except IntegrityError:
            messages.error(request, 'Registration failed. Please try again.')
            return redirect('register')

    return render(request, 'accounts/register.html')
@login_required
def user_logout(request):
    logout(request)
    messages.warning(request, "Logged Out Successfully!")
    return redirect('index')


def activate_email_account(request, email_token):
    try:
        # Validate token format first
        if not email_token or len(email_token) != 36:  # UUID4 length check
            raise PermissionDenied("Invalid activation token format")

        profile = get_object_or_404(Profile, email_token=email_token)
        
        if profile.is_email_verified:
            messages.info(request, 'Your account is already activated.')
            return redirect('login')
        
        # Activate user and mark email as verified
        user = profile.user
        if not user.is_active:
            user.is_active = True
            user.save(update_fields=['is_active'])
        
        # Clear token and mark verified
        profile.is_email_verified = True
        profile.email_token = None  # Clear the used token
        profile.save(update_fields=['is_email_verified', 'email_token'])
        
        messages.success(request, 'Account activated successfully! You can now login.')
        return redirect('login')
    
    except PermissionDenied as e:
        messages.error(request, 'Invalid activation link.')
        return redirect('register')
        
    except IntegrityError as e:  # This should be in registration view instead
        messages.error(request, 'Registration failed. Email/username already exists!')
        logger.error(f"Registration error: {str(e)}")
        return redirect('register')
        
    except Exception as e:
        logger.error(f"Activation error: {str(e)}", exc_info=True)
        messages.error(request, 'Account activation failed. Please try registering again.')
        return redirect('register')
@login_required
def add_to_cart(request, uid):
    try:
        variant = request.GET.get('size')
        product = get_object_or_404(Product, uid=uid)
        
        if not variant:
            messages.warning(request, 'Please select a size variant!')
            return redirect(request.META.get('HTTP_REFERER', reverse('product_detail', args=[product.slug])))

        # Validate size variant
        size_variant = get_object_or_404(SizeVariant, size_name=variant)
        if size_variant not in product.size_variant.all():
            messages.error(request, 'Invalid size for this product!')
            return redirect(reverse('product_detail', args=[product.slug]))

        # Get or create cart
        cart, _ = Cart.objects.get_or_create(user=request.user, is_paid=False)
        
        # Add to cart
        cart_item, created = CartItem.objects.get_or_create(
            cart=cart,
            product=product,
            size_variant=size_variant,
            defaults={'quantity': 1}
        )
        if not created:
            cart_item.quantity += 1
            cart_item.save()

        messages.success(request, 'Item added to cart successfully.')
        return redirect(reverse('cart'))

    except Http404:
        messages.error(request, 'Size variant does not exist!')
        return redirect(reverse('product_detail', args=[product.slug]))

    except Exception as e:
        messages.error(request, f'Error adding item to cart: {str(e)}')
        return redirect(reverse('product_detail', args=[product.slug]))


@login_required
def cart(request):
    cart_obj = None
    payment_data = None
    user = request.user

    try:
        cart_obj = Cart.objects.get(is_paid=False, user=user)

    except Exception as e:
        messages.warning(request, "Your cart is empty. Please add a product to cart.", str(e))
        return redirect(reverse('index'))

    if request.method == 'POST':
        coupon = request.POST.get('coupon')
        coupon_obj = Coupon.objects.filter(coupon_code__exact=coupon).first()

        # ... [Keep existing coupon validation logic unchanged] ...

    if cart_obj:
        total_amount = cart_obj.get_cart_total_price_after_coupon()

        # ======== Payment Gateway Integration ========
        payment_data = {
            'easypaisa': None,
            'jazzcash': None,
            'total_amount': total_amount
        }

        # Easypaisa Integration
        easypaisa_payload = {
            "storeId": settings.EASYPAISA_STORE_ID,
            "amount": total_amount,
            "postBackURL": request.build_absolute_uri(reverse('easypaisa_callback')),
            "mobileNum": user.profile.phone_number,
            "emailAddress": user.email,
            "transactionRefNum": str(cart_obj.uid)
        }

        try:
            headers = {'Content-Type': 'application/json', 'Authorization': f'Bearer {settings.EASYPAISA_SECRET_KEY}'}
            response = requests.post(
                'https://easypaisa.com.pk/api/v1/payment/create',
                data=json.dumps(easypaisa_payload),
                headers=headers,
                timeout=10
            )
            if response.status_code == 200:
                payment_data['easypaisa'] = response.json()
            else:
                messages.error(request, "Error connecting to Easypaisa")
        except Exception as e:
            messages.error(request, f"Easypaisa error: {str(e)}")

        # JazzCash Integration
        jazzcash_payload = {
            "pp_MerchantID": settings.JAZZCASH_MERCHANT_ID,
            "pp_Password": settings.JAZZCASH_PASSWORD,
            "pp_Amount": str(total_amount * 100),  # Amount in paisas
            "pp_TxnRefNo": str(cart_obj.uid),
            "pp_Description": "E-Commerce Purchase",
            "pp_TxnDateTime": datetime.now().strftime("%Y%m%d%H%M%S"),
            "pp_BillReference": str(cart_obj.uid),
            "pp_ReturnURL": request.build_absolute_uri(reverse('jazzcash_callback'))
        }

        try:
            jazz_response = requests.post(
                'https://sandbox.jazzcash.com.pk/ApplicationAPI/API/Payment/DoTransaction',
                data=jazzcash_payload,
                timeout=10
            )
            if jazz_response.status_code == 200:
                payment_data['jazzcash'] = jazz_response.json()
            else:
                messages.error(request, "Error connecting to JazzCash")
        except Exception as e:
            messages.error(request, f"JazzCash error: {str(e)}")

    context = {
        'cart': cart_obj,
        'payment_data': payment_data,
        'quantity_range': range(1, 6)
    }
    return render(request, 'accounts/cart.html', context)

@csrf_exempt
def easypaisa_callback(request):
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            transaction_id = data.get('transactionId')
            status = data.get('paymentStatus')
            cart_id = data.get('transactionRefNum')

            if status == 'PAID':
                cart = Cart.objects.get(uid=cart_id, is_paid=False)
                cart.is_paid = True
                cart.save()
                
                # Create order
                order = create_order(cart, payment_mode="Easypaisa")
                
                return JsonResponse({'status': 'success'}, status=200)
            return JsonResponse({'status': 'failed'}, status=400)
        except Exception as e:
            return JsonResponse({'status': 'error', 'message': str(e)}, status=500)

@csrf_exempt
def jazzcash_callback(request):
    if request.method == 'POST':
        try:
            data = request.POST
            status = data.get('pp_ResponseCode')
            cart_id = data.get('pp_BillReference')
            
            if status == '000':
                cart = Cart.objects.get(uid=cart_id, is_paid=False)
                cart.is_paid = True
                cart.save()
                
                # Create order
                order = create_order(cart, payment_mode="JazzCash")
                
                return redirect(reverse('payment_success'))
            return redirect(reverse('payment_failure'))
        except Exception as e:
            messages.error(request, f"Payment processing error: {str(e)}")
            return redirect('index')
@require_POST
@login_required
def update_cart_item(request):
    try:
        data = json.loads(request.body)
        cart_item_id = data.get("cart_item_id")
        quantity = int(data.get("quantity"))

        cart_item = CartItem.objects.get(uid=cart_item_id, cart__user=request.user, cart__is_paid=False)
        cart_item.quantity = quantity
        cart_item.save()

        return JsonResponse({"success": True})
    except Exception as e:
        return JsonResponse({"success": False, "error": str(e)})


def remove_cart(request, uid):
    try:
        cart_item = get_object_or_404(CartItem, uid=uid)
        cart_item.delete()
        messages.success(request, 'Item removed from cart.')

    except Exception as e:
        print(e)
        messages.warning(request, 'Error removing item from cart.')

    return HttpResponseRedirect(request.META.get('HTTP_REFERER'))


def remove_coupon(request, cart_id):
    cart = Cart.objects.get(uid=cart_id)
    cart.coupon = None
    cart.save()

    messages.success(request, 'Coupon Removed.')
    return HttpResponseRedirect(request.META.get('HTTP_REFERER'))


# Payment success view
def success(request):
    order_id = request.GET.get('order_id')
    cart = get_object_or_404(Cart, razorpay_order_id=order_id)

    # Mark the cart as paid
    cart.is_paid = True
    cart.save()

    # Create the order after payment is confirmed
    order = create_order(cart)

    context = {'order_id': order_id, 'order': order}
    return render(request, 'payment_success/payment_success.html', context)


# HTML to PDF Conversion
def render_to_pdf(template_src, context_dict={}):
    template = get_template(template_src)
    html = template.render(context_dict)

    static_root = settings.STATIC_ROOT
    css_files = [
        os.path.join(static_root, 'css', 'bootstrap.css'),
        os.path.join(static_root, 'css', 'responsive.css'),
        os.path.join(static_root, 'css', 'ui.css'),
    ]
    css_objects = [CSS(filename=css_file) for css_file in css_files]
    pdf_file = HTML(string=html).write_pdf(stylesheets=css_objects)

    response = HttpResponse(pdf_file, content_type='application/pdf')
    response['Content-Disposition'] = f'attachment; filename="invoice_{context_dict["order"].order_id}.pdf"'
    return response


def download_invoice(request, order_id):
    order = Order.objects.filter(order_id=order_id).first()
    order_items = order.order_items.all()

    context = {
        'order': order,
        'order_items': order_items,
    }

    pdf = render_to_pdf('accounts/order_pdf_generate.html', context)
    if pdf:
        return pdf
    return HttpResponse("Error generating PDF", status=400)
@login_required
def profile_view(request, username):
    # Fetch the user based on the username in the URL
    user_name = get_object_or_404(User, username=username)
    profile = user_name.profile  # Use user_name.profile, not request.user.profile

    user_form = UserUpdateForm(instance=user_name)
    profile_form = UserProfileForm(instance=profile)

    if request.method == 'POST':
        user_form = UserUpdateForm(request.POST, instance=user_name)
        profile_form = UserProfileForm(request.POST, request.FILES, instance=profile)
        if user_form.is_valid() and profile_form.is_valid():
            user_form.save()
            profile_form.save()
            messages.success(request, 'Profile updated!')
            return redirect('profile', username=user_name.username)

    context = {
        'user_name': user_name,
        'user_form': user_form,
        'profile_form': profile_form,
        'profile': profile
    }
    return render(request, 'accounts/profile.html', context)

@login_required
def change_password(request):
    if request.method == 'POST':
        form = CustomPasswordChangeForm(request.user, request.POST)
        if form.is_valid():
            user = form.save()
            update_session_auth_hash(request, user)  # Important!
            messages.success(request, 'Your password was successfully updated!')
            return HttpResponseRedirect(request.META.get('HTTP_REFERER'))
        else:
            messages.warning(request, 'Please correct the error below.')
    else:
        form = CustomPasswordChangeForm(request.user)
    return render(request, 'accounts/change_password.html', {'form': form})


@login_required
def update_shipping_address(request):
    shipping_address = ShippingAddress.objects.filter(
        user=request.user, current_address=True).first()

    if request.method == 'POST':
        form = ShippingAddressForm(request.POST, instance=shipping_address)
        if form.is_valid():
            shipping_address = form.save(commit=False)
            shipping_address.user = request.user
            shipping_address.current_address = True
            shipping_address.save()

            messages.success(request, "The Address Has Been Successfully Saved/Updated!")

            form = ShippingAddressForm()
        else:
            form = ShippingAddressForm(request.POST, instance=shipping_address)
    else:
        form = ShippingAddressForm(instance=shipping_address)

    return render(request, 'accounts/shipping_address_form.html', {'form': form})


# Order history view
@login_required
def order_history(request):
    orders = Order.objects.filter(user=request.user).order_by('-order_date')
    return render(request, 'accounts/order_history.html', {'orders': orders})


# Create an order view
def create_order(cart, payment_mode):
    order, created = Order.objects.get_or_create(
        user=cart.user,
        order_id=cart.uid,  # Using cart UID instead of Razorpay ID
        defaults={
            'payment_status': "Paid",
            'shipping_address': cart.user.profile.shipping_address,
            'payment_mode': payment_mode,
            'order_total_price': cart.get_cart_total(),
            'coupon': cart.coupon,
            'grand_total': cart.get_cart_total_price_after_coupon(),
        }
    )

    # Create OrderItem instances
    cart_items = CartItem.objects.filter(cart=cart)
    for cart_item in cart_items:
        OrderItem.objects.get_or_create(
            order=order,
            product=cart_item.product,
            size_variant=cart_item.size_variant,
            color_variant=cart_item.color_variant,
            quantity=cart_item.quantity,
            product_price=cart_item.get_product_price()
        )

    return order



# Order Details view
@login_required
def order_details(request, order_id):
    order = get_object_or_404(Order, order_id=order_id, user=request.user)
    order_items = OrderItem.objects.filter(order=order)
    context = {
        'order': order,
        'order_items': order_items,
        'order_total_price': sum(item.get_total_price() for item in order_items),
        'coupon_discount': order.coupon.discount_amount if order.coupon else 0,
        'grand_total': order.get_order_total_price()
    }
    return render(request, 'accounts/order_details.html', context)


# Delete user account feature
@login_required
def delete_account(request):
    if request.method == 'POST':
        user = request.user
        logout(request)
        user.delete()
        messages.success(request, "Your account has been deleted successfully.")
        return redirect('index')
