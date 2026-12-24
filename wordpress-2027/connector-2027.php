<?php
/**
 * Plugin Name: 2027 Connector
 * Description: ربط 2027 Agent Hub مع WordPress عبر REST API وصلاحيات المستخدم.
 * Version: 1.1.0
 * Requires PHP: 7.4
 * Author: 2027 Agent Hub
 * Text Domain: connector-2027
 */
defined('ABSPATH') || exit;

add_action('rest_api_init', function () {
    register_rest_route('agent2027/v1', '/status', [
        'methods' => 'GET',
        'permission_callback' => function () { return current_user_can('read'); },
        'callback' => function () {
            $user = wp_get_current_user();
            return rest_ensure_response([
                'connected' => true, 'site' => get_bloginfo('name'),
                'url' => home_url('/'), 'wp_version' => get_bloginfo('version'),
                'user' => $user->user_login, 'roles' => $user->roles,
                'capabilities' => [
                    'edit_posts' => current_user_can('edit_posts'),
                    'publish_posts' => current_user_can('publish_posts'),
                    'edit_pages' => current_user_can('edit_pages'),
                    'upload_files' => current_user_can('upload_files'),
                    'manage_options' => current_user_can('manage_options'),
                    'install_plugins' => current_user_can('install_plugins'),
                    'edit_users' => current_user_can('edit_users'),
                ],
            ]);
        },
    ]);
    register_rest_route('agent2027/v1', '/seo', [
        'methods' => 'GET',
        'permission_callback' => function () { return current_user_can('edit_posts'); },
        'callback' => function (WP_REST_Request $request) {
            $limit = min(50, max(1, absint($request->get_param('limit') ?: 20)));
            $posts = get_posts(['post_type' => ['post', 'page'], 'post_status' => ['publish', 'draft'], 'posts_per_page' => $limit]);
            $out = [];
            foreach ($posts as $post) {
                $description = get_post_meta($post->ID, '_yoast_wpseo_metadesc', true);
                if (!$description) $description = get_post_meta($post->ID, 'rank_math_description', true);
                $out[] = [
                    'id' => $post->ID, 'type' => $post->post_type,
                    'status' => $post->post_status, 'title' => get_the_title($post),
                    'url' => get_permalink($post), 'meta_description' => $description,
                    'featured_image' => has_post_thumbnail($post->ID),
                    'modified_gmt' => $post->post_modified_gmt,
                ];
            }
            return rest_ensure_response(['items' => $out, 'count' => count($out)]);
        },
    ]);
});
add_action('admin_menu', function () {
    add_management_page('2027 Connector', '2027 Connector', 'manage_options', 'connector-2027', function () {
        if (!current_user_can('manage_options')) return;
        echo '<div class="wrap"><h1>2027 Connector</h1>';
        echo '<p>الربط عبر WordPress Application Passwords مع حساب له الصلاحيات المطلوبة. لا تخزن الإضافة كلمات مرور المستخدمين.</p>';
        echo '<p>نقطة التحقق: <code>' . esc_html(rest_url('agent2027/v1/status')) . '</code></p>';
        echo '<p>إنشاء كلمة مرور تطبيق: <a href="' . esc_url(admin_url('profile.php#application-passwords-section')) . '">الملف الشخصي</a>.</p></div>';
    });
});

/**
 * WPVibe-style one-click pairing. Only an authenticated administrator can initiate
 * pairing. A random site-scoped key is generated and transferred over HTTPS.
 */
add_action('admin_post_agent2027_connect', function () {
    if (!current_user_can('manage_options')) wp_die('Insufficient permissions.');
    check_admin_referer('agent2027_connect');
    $key = bin2hex(random_bytes(32));
    $site = home_url('/');
    $previous_key = get_option('agent2027_bridge_token', '');
    update_option('agent2027_bridge_token', hash('sha256', $key), false);
    $result = wp_remote_post('https://mzak.tech/api/2027/connect', [
        'timeout' => 20,
        'sslverify' => true,
        'headers' => ['Content-Type' => 'application/json'],
        'body' => wp_json_encode([
            'site' => $site, 'site_name' => get_bloginfo('name'),
            'token' => $key, 'callback' => rest_url('agent2027/v1/bridge'),
        ]),
    ]);
    if (is_wp_error($result) || wp_remote_retrieve_response_code($result) !== 200) {
        update_option('agent2027_bridge_token', $previous_key, false);
        set_transient('agent2027_connection_notice', 'فشل الاتصال بالخادم. لم يتم حفظ التفويض.', 60);
    } else {
        update_option('agent2027_connected_at', time(), false);
        set_transient('agent2027_connection_notice', 'تم تسجيل اتصال 2027 على الخادم. يلزم تأكيد الصلاحيات داخل التطبيق.', 60);
    }
    wp_safe_redirect(admin_url('tools.php?page=connector-2027'));
    exit;
});
add_action('rest_api_init', function () {
    register_rest_route('agent2027/v1', '/bridge', [
        'methods' => ['GET','POST'],
        'permission_callback' => function (WP_REST_Request $request) {
            $authorization = $request->get_header('authorization');
            $prefix = 'Bearer ';
            if (strncmp($authorization, $prefix, strlen($prefix)) !== 0) return false;
            $key = substr($authorization, strlen($prefix));
            $hash = get_option('agent2027_bridge_token', '');
            return $hash && hash_equals($hash, hash('sha256', $key));
        },
        'callback' => function (WP_REST_Request $request) {
            if ($request->get_method() === 'GET') return rest_ensure_response([
                'connected' => true, 'site' => home_url('/'),
                'permissions' => ['posts','pages','media','seo_inventory'],
            ]);
            $action = sanitize_key($request->get_param('action'));
            if ($action === 'create_post') {
                $type = $request->get_param('post_type') === 'page' ? 'page' : 'post';
                $status = $request->get_param('status') === 'publish' ? 'publish' : 'draft';
                $data = [
                    'post_type' => $type, 'post_status' => $status,
                    'post_title' => sanitize_text_field($request->get_param('title')),
                    'post_content' => wp_kses_post($request->get_param('content')),
                ];
                $id = wp_insert_post($data, true);
                if (is_wp_error($id)) return new WP_Error('agent2027_post_error', $id->get_error_message(), ['status'=>400]);
                return rest_ensure_response(['ok'=>true,'id'=>$id,'url'=>get_permalink($id)]);
            }
            if ($action === 'update_post') {
                $id = absint($request->get_param('id'));
                $post = get_post($id);
                if (!$post || !in_array($post->post_type, ['post','page'], true)) return new WP_Error('not_found','Post not found',['status'=>404]);
                $data = ['ID'=>$id];
                if ($request->has_param('title')) $data['post_title'] = sanitize_text_field($request->get_param('title'));
                if ($request->has_param('content')) $data['post_content'] = wp_kses_post($request->get_param('content'));
                if ($request->has_param('status')) $data['post_status'] = $request->get_param('status') === 'publish' ? 'publish' : 'draft';
                $updated = wp_update_post($data, true);
                if (is_wp_error($updated)) return new WP_Error('agent2027_update_error', $updated->get_error_message(), ['status'=>400]);
                return rest_ensure_response(['ok'=>true,'id'=>$id,'url'=>get_permalink($id)]);
            }
            return new WP_Error('unsupported_action','Unsupported action',['status'=>400]);
        },
    ]);
});
add_action('admin_notices', function () {
    if (!current_user_can('manage_options')) return;
    $message = get_transient('agent2027_connection_notice');
    if ($message) { delete_transient('agent2027_connection_notice'); echo '<div class="notice notice-info is-dismissible"><p>' . esc_html($message) . '</p></div>'; }
});
add_action('admin_footer-tools_page_connector-2027', function () {
    if (!current_user_can('manage_options')) return;
    echo '<div class="wrap"><h2>ربط بنقرة واحدة مع 2027 Agent Hub</h2><form action="' . esc_url(admin_url('admin-post.php')) . '" method="post">';
    echo '<input type="hidden" name="action" value="agent2027_connect">';
    wp_nonce_field('agent2027_connect');
    submit_button(get_option('agent2027_connected_at') ? 'إعادة الربط مع ليان' : 'ربط مع ليان');
    echo '</form><p>تنتقل بيانات التفويض إلى خادم mzak.tech عبر HTTPS. عند إعادة الربط يُلغى مفتاح الاتصال السابق.</p></div>';
});
