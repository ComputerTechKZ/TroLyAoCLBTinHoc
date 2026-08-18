import moderngl, numpy as np, pygame

VERTEX_SHADER = """
#version 330
in vec2 in_position;
in vec2 in_texcoord;
out vec2 v_texcoord;
out vec2 v_position;
void main() {
    v_texcoord = in_texcoord;
    v_position = in_position;
    gl_Position = vec4(in_position, 0.0, 1.0);
}
"""

FRAGMENT_SHADER = """
#version 330
in vec2 v_texcoord;
in vec2 v_position;
out vec4 f_color;

uniform sampler2D tex0;
uniform float u_time;
uniform vec2 u_model_size;
uniform vec2 u_offset;
uniform vec2 u_offset2;
uniform float u_wave_size;
uniform float u_amplitude;
uniform float u_offsetBreath;
uniform float u_speed;
uniform float u_bulge;

void main() {
    vec2 diff = (u_offset / u_model_size) - v_texcoord;
    diff.x *= u_model_size.x / u_model_size.y;
    float strength = sin(u_time*u_speed + 4.5 + u_offsetBreath) * u_bulge
                      * smoothstep(0.2, 0.1, length(diff));
    vec2 UV1 = strength * ((u_offset / u_model_size) - v_texcoord);

    vec2 diff2 = (u_offset2 / u_model_size) - v_texcoord;
    diff2.x *= u_model_size.x / u_model_size.y;
    float strength2 = cos(u_time*u_speed + u_offsetBreath) * u_bulge
                       * smoothstep(0.1, 0.05, length(diff2));
    vec2 UV2 = strength2 * ((u_offset2 / u_model_size) - v_texcoord);

    vec2 uv = v_texcoord + UV1 + UV2;
    vec2 center_dist = 1.0 - abs(uv - 0.5) / 0.5;
    float arg = sin(u_time*u_speed + u_offsetBreath + 4.5
                     + v_position.x / u_wave_size) * 0.5;
    vec2 uv0 = uv + arg / u_amplitude * center_dist;

    f_color = texture(tex0, uv0);
}
"""

class BreathingShader:
    def __init__(self, width, height, offset1, offset2,
                 wave_size=3000.0, amplitude=55.0, offset_breath=2.0,
                 speed=1.2, bulge=0.06):
        """
        speed: tốc độ nhịp thở (mặc định gốc là 1.2, tăng lên cho nhịp nhanh/rõ hơn)
        bulge: biên độ phồng ngực/bụng (mặc định gốc là 0.03, tăng lên cho rõ hơn)
        amplitude: càng NHỏ thì sóng đổ toàn thân càng MẠNH (mặc định gốc 100)
        """
        self.width, self.height = width, height
        self.ctx = moderngl.create_standalone_context()
        self.prog = self.ctx.program(vertex_shader=VERTEX_SHADER, fragment_shader=FRAGMENT_SHADER)

        vertices = np.array([
            -1, -1, 0, 1,
             1, -1, 1, 1,
            -1,  1, 0, 0,
             1,  1, 1, 0,
        ], dtype='f4')
        vbo = self.ctx.buffer(vertices.tobytes())
        self.vao = self.ctx.vertex_array(self.prog, [(vbo, '2f 2f', 'in_position', 'in_texcoord')])

        self.texture = self.ctx.texture((width, height), 4)
        self.texture.filter = (moderngl.LINEAR, moderngl.LINEAR)
        self.fbo = self.ctx.framebuffer(color_attachments=[self.ctx.texture((width, height), 4)])

        self.prog['u_model_size'].value = (width, height)
        self.prog['u_offset'].value = offset1
        self.prog['u_offset2'].value = offset2
        self.prog['u_wave_size'].value = wave_size
        self.prog['u_amplitude'].value = amplitude
        self.prog['u_offsetBreath'].value = offset_breath
        self.prog['u_speed'].value = speed
        self.prog['u_bulge'].value = bulge

    def render(self, pygame_surface, now):
        data = pygame.image.tobytes(pygame_surface, "RGBA", True)
        self.texture.write(data)

        self.fbo.use()
        self.ctx.clear(0, 0, 0, 0)
        self.texture.use(0)
        self.prog['u_time'].value = now
        self.vao.render(moderngl.TRIANGLE_STRIP)

        out_data = self.fbo.read(components=4)
        result = pygame.image.frombuffer(out_data, (self.width, self.height), "RGBA")
        return result