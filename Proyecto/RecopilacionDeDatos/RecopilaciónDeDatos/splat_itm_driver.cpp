// Driver de investigación para la rutina point_to_point_ITM de SPLAT! 1.4.2.
// Se enlaza con el itwom3.0.cpp original, sin modificarlo. Ver verificar_itm_splat.py.
#include <iomanip>
#include <iostream>
#include <vector>

void point_to_point_ITM(double[], double, double, double, double, double,
                       double, int, int, double, double, double&, char*, int&);

int main() {
    int intervalos, clima, polarizacion;
    double paso, h_tx, h_rx, epsilon, sigma, n0, frecuencia;
    while (std::cin >> intervalos >> paso >> h_tx >> h_rx >> epsilon >> sigma
                    >> n0 >> frecuencia >> clima >> polarizacion) {
        if (intervalos < 2 || paso <= 0) return 2;
        std::vector<double> perfil(intervalos + 3);
        perfil[0] = intervalos;
        perfil[1] = paso;
        for (int i = 2; i < intervalos + 3; ++i)
            if (!(std::cin >> perfil[i])) return 3;
        double perdida;
        int aviso;
        char modo[256] = {};
        point_to_point_ITM(perfil.data(), h_tx, h_rx, epsilon, sigma, n0,
                          frecuencia, clima, polarizacion, 0.5, 0.5,
                          perdida, modo, aviso);
        std::cout << std::setprecision(17) << perdida << ' ' << aviso << '\n';
    }
    return std::cin.eof() ? 0 : 4;
}
