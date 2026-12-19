import logo from './assets/brand/lanesure.svg';
import fallback from './assets/brand/lanesure.png';
import shield from './assets/brand/road-shield.svg';

export function Brand() {
  return (
    <a href="#home" className="brand" aria-label="LaneSure support home">
      <picture>
        <source srcSet={logo} type="image/svg+xml" />
        <img src={fallback} alt="LaneSure" width="2172" height="724" />
      </picture>
    </a>
  );
}

export function Shield({size = 28}: {size?: number}) {
  return <img src={shield} width={size} height={size} alt="" />;
}
